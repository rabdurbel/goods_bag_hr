from odoo import fields, models, api, _, exceptions
from datetime import timedelta, datetime
from odoo.addons.resource.models.resource import float_to_time, HOURS_PER_DAY
from odoo.exceptions import ValidationError
import calendar


class LeaveInherit(models.Model):
    _inherit = 'hr.leave'

    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirm'),
        ('validate1', 'Department'),
        ('hr', 'HR'),
        ('unit', 'Unit'),
        ('management', 'Management'),
        ('validate', 'Validated'),
        ('refuse', 'Refused'),
        ('cancel', 'Cancelled'),
    ], string='Status', readonly=True, copy=False, tracking=True, default='draft')
    leave_policy = fields.Text(string="Policy", store=True)
    leave_balance_details = fields.Html(
        string="Leave Balance Details",
        compute="_compute_leave_balance_details",
        help="Shows the balance for each leave type."
    )
    number_of_hours_display = fields.Float(
        store=True,  # Now stored in DB
        compute='_compute_number_of_hours_display'
    )
    leave_attachment = fields.Binary(string="Leave Attachment")

    # inherit this function from base and change the logic
    @api.constrains('date_from', 'date_to', 'employee_id')
    def _check_date_state(self):
        # Completely skip the original validation
        # You can add your own custom validation logic here if needed
        return

    # employee wise holiday status filter based on his company
    @api.onchange('employee_id')
    def _onchange_employee_id_filter_holiday_status(self):
        """
        Filter holiday status based on the selected employee's company
        """
        for leave in self:
            if leave.employee_id and leave.employee_id.company_id:
                company_id = leave.employee_id.company_id.id
                return {
                    'domain': {
                        'holiday_status_id': [
                            '|',  # OR condition
                            ('company_id', '=', False),  # Global leave types (no company)
                            ('company_id', '=', company_id)  # Leave types for employee's company
                        ]
                    }
                }
            else:
                # If no employee selected, show all leave types
                return {
                    'domain': {
                        'holiday_status_id': []
                    }
                }

    def write(self, values):
        # ✅ Extended permission check
        is_officer = (
            self.env.user.has_group('hr_holidays.group_hr_holidays_user')
            or self.env.user.has_group('hr_holidays.group_hr_holidays_responsible')
            or self.env.su
        )
        if not is_officer and values.keys() - {'message_main_attachment_id'}:
            if any(hol.date_from and hol.date_from.date() < fields.Date.today() for hol in self):
                raise UserError(
                    _('You must have manager rights to modify/validate a time off that already begun')
                )

        return super(LeaveInherit, self).write(values)

    @api.onchange('employee_id')
    def _onchange_employee_id(self):
        self._compute_leave_balance_details()

    def name_get(self):
        result = []
        for record in self:
            # Only show the employee name and leave type, excluding the duration
            name = f"{record.employee_id.name} on {record.holiday_status_id.name}"
            result.append((record.id, name))
        return result


    # @api.depends('employee_id', 'holiday_status_id', 'request_date_from', 'request_date_to')
    def _compute_leave_balance_details(self):
        for record in self:
            leave_balance_text = """
                    <table style="width: 100%; border-collapse: collapse;">
                        <thead>
                            <tr style="border-bottom: 1px solid #ddd;">
                                <th style="padding: 8px; text-align: left;">Leave Type</th>
                                <th style="padding: 8px; text-align: left;">Acquired</th>
                                <th style="padding: 8px; text-align: left;">Used</th>
                                <th style="padding: 8px; text-align: left;">Balance</th>
                            </tr>
                        </thead>
                        <tbody>
                """

            if not record.employee_id:
                record.leave_balance_details = "<p>No employee selected.</p>"
                continue

            leave_types = self.env['hr.leave.type'].search([])
            current_year_start = fields.Date.today().replace(month=1, day=1)
            current_year_end = fields.Date.today().replace(month=12, day=31)
            leave_balance_dict = {}

            for leave_type in leave_types:
                if leave_type.name not in leave_balance_dict:
                    leave_balance_dict[leave_type.name] = {
                        'allocated': 0,
                        'consumed': 0,
                    }
                consumed_hours = sum(leave.number_of_hours_display for leave in self.env['hr.leave'].search([
                    ('employee_id', '=', record.employee_id.id),
                    ('state', '=', 'validate'),
                    ('holiday_status_id', '=', leave_type.id),
                    ('request_date_from', '>=', current_year_start),
                    ('request_date_to', '<=', current_year_end),
                ]))
                leave_balance_dict[leave_type.name]['consumed'] += consumed_hours
                # leaves = self.env['hr.leave'].search([
                #     ('employee_id', '=', record.employee_id.id),
                #     ('state', '=', 'validate'),
                #     ('holiday_status_id', '=', leave_type.id),
                #     ('request_date_from', '>=', current_year_start),
                #     ('request_date_to', '<=', current_year_end),
                # ])
                # consumed_hours = 0
                # for leave in leaves:
                #     if leave.request_unit_hours:
                #         # Use leave_hours when request_unit_hours is True
                #         consumed_hours += leave.leave_hours
                #     else:
                #         # Fall back to number_of_hours_display
                #         consumed_hours += leave.number_of_hours_display
                # leave_balance_dict[leave_type.name]['consumed'] += consumed_hours
                # Define leave allocation and consumption rules
                if leave_type.name == "Casual Leave":
                    joining_date = record.employee_id.initial_employment_date
                    # eligible_for_casual = joining_date and (fields.Date.today() - joining_date).days >= 180
                    # leave_balance_dict[leave_type.name]['allocated'] = 90 if eligible_for_casual else 0
                    today = fields.Date.today()
                    if not joining_date:
                        leave_balance_dict[leave_type.name]['allocated'] = 0
                        continue

                    # Check eligibility (180 days condition from joining date)
                    days_employed = (today - joining_date).days
                    eligible_for_casual = days_employed >= 180

                    if not eligible_for_casual:
                        leave_balance_dict[leave_type.name]['allocated'] = 0
                        continue

                    # If eligible, calculate pro-rated casual leave for current year
                    if joining_date <= current_year_end:
                        # Employee is eligible and joined before current year end
                        if joining_date > current_year_start:
                            # Employee joined during the current year
                            days_in_year = (current_year_end - joining_date).days + 1
                        else:
                            # Employee joined before current year started
                            days_in_year = (current_year_end - current_year_start).days + 1

                        # Calculate pro-rated casual leave (90 hours for full year of 365 days)
                        allocated_hours = (days_in_year / 365) * 90
                        leave_balance_dict[leave_type.name]['allocated'] = round(allocated_hours, 2)
                    else:
                        # Employee joined after current year end
                        leave_balance_dict[leave_type.name]['allocated'] = 0

                elif leave_type.name == "Sick Leave":
                    # days_employed = (fields.Date.today() - record.employee_id.initial_employment_date).days
                    # leave_balance_dict[leave_type.name]['allocated'] = 126 if days_employed >= 180 else (days_employed // 30) * 9
                    joining_date = record.employee_id.initial_employment_date
                    today = fields.Date.today()
                    if not joining_date:
                        leave_balance_dict[leave_type.name]['allocated'] = 0
                        continue
                    # Check eligibility (180 days condition)
                    days_employed = (today - joining_date).days
                    eligible_for_sick = days_employed >= 180
                    if not eligible_for_sick:
                        # For employees with less than 180 days: (days_employed // 30) * 9
                        allocated_hours = (days_employed // 30) * 9
                        leave_balance_dict[leave_type.name]['allocated'] = allocated_hours
                        continue

                    # If eligible, calculate pro-rated sick leave for current year
                    if joining_date <= current_year_end:
                        if joining_date > current_year_start:
                            days_in_year = (current_year_end - joining_date).days + 1
                        else:
                            days_in_year = (current_year_end - current_year_start).days + 1

                        allocated_hours = (days_in_year / 365) * 126
                        leave_balance_dict[leave_type.name]['allocated'] = round(allocated_hours, 2)
                    else:
                        leave_balance_dict[leave_type.name]['allocated'] = 0

                elif leave_type.name == "Lieu Leave":
                    # Calculate acquired Lieu hours based on attendance records
                    lieu_available = self.env['hr.attendance'].search_count([
                        ('employee_id', '=', record.employee_id.id),
                        ('check_in', '>=', current_year_start),
                        ('check_out', '<=', current_year_end),
                        ('emp_status', 'in', ['lieu','lieu_applied']),
                    ])
                    leave_balance_dict[leave_type.name]['allocated'] = lieu_available * 9
                    # allocated_hours = lieu_available * 9
                elif leave_type.name == "Short Leave":
                    leave_balance_dict[leave_type.name]['allocated'] = "-"
                    leave_balance_dict[leave_type.name]['balance'] = "-"
                    continue
                elif leave_type.name == "Leave Without Pay":
                    leave_balance_dict[leave_type.name]['allocated'] = "-"
                    leave_balance_dict[leave_type.name]['balance'] = "-"
                elif leave_type.name == "Earn Leave":
                    earn_leave_type = self.env['hr.leave.type'].search([
                        ('name', '=', 'Earn Leave'),
                        ('company_id', '=', record.employee_id.company_id.id),
                    ], limit=1)
                    if earn_leave_type:
                        # Calculate Earn Leave based on present days (1 day per 18 present days)
                        joining_date = record.employee_id.initial_employment_date
                        if joining_date:
                            # Total present days since joining date
                            attendance_records = self.env['hr.attendance'].search([
                                ('employee_id', '=', record.employee_id.id),
                                ('check_in', '>=', joining_date),
                                ('check_in', '<=', fields.Date.today()),  # Until today
                            ])
                            total_present_days = len(attendance_records)
                            earned_leave = (total_present_days // 18) * 9  # 1 day Earn Leave per 18 present days
                            # Find "Earn Leave" leave type ID
                            earn_leave_type = self.env['hr.leave.type'].search([('name', '=', 'Earn Leave')], limit=1)
                            # Calculate consumed Earn Leave only if Earn Leave type exists
                            consumed_earn_leave = 0
                            if earn_leave_type:
                                consumed_earn_leave = sum(leave.number_of_days for leave in self.env['hr.leave'].search([
                                    ('employee_id', '=', record.employee_id.id),
                                    ('state', '=', 'validate'),
                                    ('holiday_status_id', '=', earn_leave_type.id),  # Match Earn Leave specifically
                                    ('request_date_from', '>=', joining_date),  # From joining date
                                    ('request_date_to', '<=', fields.Date.today()),  # Until today
                                ]))
                            leave_balance_dict[leave_type.name]['allocated'] = earned_leave
                            leave_balance_dict[leave_type.name]['consumed'] = consumed_earn_leave

            # Generate consolidated rows for each leave type
            # Display each leave type once with consolidated totals
            for leave_type_name, balance in leave_balance_dict.items():
                if balance['allocated'] == 0 and balance['consumed'] == 0:
                    continue  # Skip if both allocated and consumed are zero

                # Calculate balance if allocation is numeric, exclude "Leave Without Pay"
                if leave_type_name == "Leave Without Pay":
                    balance_hours = "-"
                # elif isinstance(balance['allocated'], int):
                elif isinstance(balance['allocated'], (int, float)) and balance['allocated'] != "-":
                    balance_hours = balance['allocated'] - balance['consumed']
                else:
                    balance_hours = "-"
                # Format consumed and balance hours to two decimal points
                # consumed_hours_formatted = f"{balance['consumed']:.2f}" if isinstance(balance['consumed'],(int, float)) else balance['consumed']
                # balance_hours_formatted = f"{balance_hours:.2f}" if isinstance(balance_hours,(int, float)) else balance_hours
                # Format values for display
                allocated_display = f"{balance['allocated']:.2f}" if isinstance(balance['allocated'],(int, float)) else balance['allocated']
                consumed_display = f"{balance['consumed']:.2f}" if isinstance(balance['consumed'],(int, float)) else balance['consumed']
                balance_display = f"{balance_hours:.2f}" if isinstance(balance_hours,(int, float)) else balance_hours
                leave_balance_text += f"""
                            <tr style="border-bottom: 1px solid #ddd;">
                                <td style="padding: 8px;">{leave_type_name}</td>
                                <td style="padding: 8px;">{allocated_display} hours</td>
                                <td style="padding: 8px;">{consumed_display} hours</td>
                                <td style="padding: 8px;">{balance_display}</td>
                            </tr>
                        """

            leave_balance_text += "</tbody></table>"
            print("leave_balance_text ", leave_balance_text)
            record.leave_balance_details = leave_balance_text

    @api.constrains('request_hour_from', 'request_hour_to', 'request_unit_hours', 'date_from')
    def _check_hour_duration(self):
        for record in self:
            if record.request_unit_hours and record.request_hour_from and record.request_hour_to:
                from_time = float(record.request_hour_from)
                to_time = float(record.request_hour_to)

                # Calculate the duration in hours
                duration = to_time - from_time

                # Check if the duration is at least 1 hour
                if duration < 1:
                    raise ValidationError("The time duration must be at least 1 hour when you will take leave.")

                # Check calendar attendance
                calendar = record.employee_id.resource_calendar_id
                if not calendar:
                    raise ValidationError("No resource calendar found for this employee.")

                # Get attendance slots
                attendance_slots = calendar.attendance_ids

                # Get custom times
                leave_date = fields.Date.from_string(record.date_from)
                custom_in = self._get_custom_in_punch_time(record.employee_id.id, leave_date)
                custom_out = self._get_custom_out_punch_time(record.employee_id.id, leave_date)

                # Determine allowed time range
                if custom_in and custom_out:
                    # Both custom times exist
                    allowed_from = custom_in
                    allowed_to = custom_out
                    from_source = "custom in punch"
                    to_source = "custom out punch"
                elif custom_in:
                    # Only custom in time exists
                    allowed_from = custom_in
                    allowed_to = max([float(slot.hour_to) for slot in attendance_slots]) if attendance_slots else 24.0
                    from_source = "custom in punch"
                    to_source = "calendar"
                elif custom_out:
                    # Only custom out time exists
                    allowed_from = min(
                        [float(slot.hour_from) for slot in attendance_slots]) if attendance_slots else 0.0
                    allowed_to = custom_out
                    from_source = "calendar"
                    to_source = "custom out punch"
                else:
                    # No custom times, use calendar
                    calendar_slot = attendance_slots[0] if attendance_slots else None
                    if not calendar_slot:
                        raise ValidationError("No attendance hours defined.")
                    allowed_from = float(calendar_slot.hour_from)
                    allowed_to = float(calendar_slot.hour_to)
                    from_source = "calendar"
                    to_source = "calendar"

                # Format times for error messages
                from_hour = int(allowed_from)
                from_min = int((allowed_from - from_hour) * 60)
                to_hour = int(allowed_to)
                to_min = int((allowed_to - to_hour) * 60)

                formatted_from = f"{from_hour:02d}:{from_min:02d}"
                formatted_to = f"{to_hour:02d}:{to_min:02d}"

                # Validation with grace period (15 minutes)
                grace_period = 0.25  # 15 minutes

                if from_time < allowed_from - grace_period:
                    raise ValidationError(
                        f"Your leave start time ({from_time:.2f}) is before your allowed start time "
                        f"({formatted_from}) based on {from_source}."
                    )

                if to_time > allowed_to + grace_period:
                    raise ValidationError(
                        f"Your leave end time ({to_time:.2f}) is after your allowed end time "
                        f"({formatted_to}) based on {to_source}."
                    )

                # Strict validation (without grace period) for actual working hours
                if from_time < allowed_from:
                    raise ValidationError(
                        f"You cannot start leave before {formatted_from} ({from_source})."
                    )

                if to_time > allowed_to:
                    raise ValidationError(
                        f"You cannot end leave after {formatted_to} ({to_source})."
                    )

    def _get_custom_in_punch_time(self, employee_id, leave_date):
        """
        Find custom in punch time for given employee and date
        """
        employee = self.env['hr.employee'].browse(employee_id)
        company_id = employee.company_id.id if employee.company_id else False

        if not company_id:
            return False

        custom_punch = self.env['custom.in.punch.time'].search([
            ('company', '=', company_id),
            ('date_from', '<=', leave_date),
            ('date_to', '>=', leave_date)
        ], limit=1)

        return custom_punch.in_punch_time if custom_punch else False

    def _get_custom_out_punch_time(self, employee_id, leave_date):
        """
        Find custom out punch time for given employee and date
        """
        employee = self.env['hr.employee'].browse(employee_id)
        company_id = employee.company_id.id if employee.company_id else False

        if not company_id:
            return False

        custom_punch = self.env['custom.out.punch.time'].search([
            ('company', '=', company_id),
            ('date_from', '<=', leave_date),
            ('date_to', '>=', leave_date)
        ], limit=1)

        return custom_punch.out_punch_time if custom_punch else False



    # @api.constrains('request_hour_from', 'request_hour_to', 'request_unit_hours')
    # def _check_hour_duration(self):
    #     for record in self:
    #         if record.request_unit_hours and record.request_hour_from and record.request_hour_to:
    #             from_time = float(record.request_hour_from)
    #             to_time = float(record.request_hour_to)
    #             # Calculate the duration in hours
    #             duration = to_time - from_time
    #             # Check if the duration is less than 2 hours
    #             if duration < 1:
    #                 raise ValidationError("The time duration must be at least hours when you will take leave.")
    #             calendar = record.employee_id.resource_calendar_id
    #             if calendar:
    #                 # Retrieve attendance slots from the calendar
    #                 attendance_slots = calendar.attendance_ids
    #                 # Check if the requested hours fall within any of the attendance slots
    #                 within_hours = any(
    #                     (from_time >= (float(slot.hour_from) - 0.25) and to_time <= float(slot.hour_to))
    #                     for slot in attendance_slots
    #                 )
    #                 if not within_hours:
    #                     raise ValidationError(
    #                         "The requested hours must be within your scheduled attendance hours.")
    #             else:
    #                 raise ValidationError("No resource calendar found for this employee.")

    @api.onchange('holiday_status_id')
    def onchange_policy(self):
        if self.holiday_status_id:
            policy = self.env['leave.policy'].search([('leave_name.name', '=', self.holiday_status_id.name)], limit=1)
            if policy:
                self.leave_policy = policy.policy
            else:
                self.leave_policy = None
        else:
            self.leave_policy = None

    # @api.model
    # def create(self, vals):
    #     # leave_type = vals.get('holiday_status_id') or self.env.context.get('default_holiday_status_id')
    #     leave_type = self.holiday_status_id
    #     if leave_type and leave_type.name == 'Sick Leave' and vals.get('number_of_days', 0.0) > 2 and not self._check_attachments(vals):
    #         raise ValidationError(_("You must attach documents when Sick Leave exceeds 2 days."))
    #     return super(LeaveInherit, self).create(vals)

    @api.model
    def create(self, vals):
        leave_type = self.env['hr.leave.type'].browse(vals.get('holiday_status_id'))
        employee_id = vals.get('employee_id')
        date_from = vals.get('request_date_from')
        date_to = vals.get('request_date_to')
        request_unit = vals.get('request_unit_hours')
        number_of_hours = vals.get('number_of_hours_display', 0)
        # Check if both date_from and date_to are provided
        if date_from and date_to and not request_unit:
            start_date = fields.Datetime.from_string(date_from)
            end_date = fields.Datetime.from_string(date_to)
            # Calculate total days between the dates (inclusive) and multiply by 9 hours per day
            total_days = (end_date.date() - start_date.date()).days + 1
            number_of_hours = total_days * 9  # 9 hours per day
        # If request unit is set to hours, calculate hours based on request_hour_from and request_hour_to
        if request_unit and date_from and date_to:
            request_hour_from = vals.get('request_hour_from')
            request_hour_to = vals.get('request_hour_to')
            if request_hour_from and request_hour_to:
                # Calculate the duration in hours
                number_of_hours = float(request_hour_to) - float(request_hour_from)
                if number_of_hours < 0:
                    raise exceptions.ValidationError(_("The 'To' hour must be greater than the 'From' hour."))

        # Get start and end year/month for validations
        start_date = fields.Date.from_string(date_from)
        end_date = fields.Date.from_string(date_to)
        current_year = start_date.year
        current_year_start = fields.Date.today().replace(month=1, day=1)
        current_year_end = fields.Date.today().replace(month=12, day=31)

        # Retrieve employee's join date
        employee = self.env['hr.employee'].search([('id', '=', employee_id)], limit=1)
        if not employee or not employee.initial_employment_date:
            raise exceptions.ValidationError(_("Employee's join date is not available."))
        # Calculate the number of days employed
        join_date = fields.Date.from_string(employee.initial_employment_date)
        days_employed = (datetime.today().date() - join_date).days

        # Check for leave types and apply the specific rules
        if leave_type.name == "Casual Leave":
            # Casul leave after 6month full pabe jkono month join koruk directed by Kafi Vai - 29-10-2024
            if days_employed < 180:  # 6 months = 180 days
                raise exceptions.ValidationError(_("You must be employed for at least 6 months to apply for Casual Leave."))
            # Calculate pro-rated casual leave allocation for current year
            allocated_hours = self._calculate_pro_rata_allocation(join_date, current_year_start, current_year_end,90)
            self._check_annual_limit(employee_id, leave_type.id, current_year, allocated_hours, number_of_hours)

        elif leave_type.name == "Sick Leave":
            # Check if the leave is being applied within the first 6 months
            if days_employed < 180:
                # Calculate the maximum available Sick Leave based on months employed
                months_employed = days_employed // 30
                max_sick_hours = months_employed * 9

                # Count the Sick Leave taken so far within the employed period
                sick_leave_taken = sum(leave.number_of_hours_display for leave in self.env['hr.leave'].search([
                    ('employee_id', '=', employee_id),
                    ('holiday_status_id', '=', leave_type.id),
                    ('request_date_from', '>=', join_date),
                    ('request_date_to', '<=', end_date),
                ]))

                remaining_sick_hours = max_sick_hours - sick_leave_taken
                if remaining_sick_hours <= 0:
                    raise exceptions.ValidationError(_("You have already used the maximum allowable Sick Leave."))

                if number_of_hours > remaining_sick_hours:
                    raise exceptions.ValidationError(
                        _("You can only take a maximum of %s hours of Sick Leave this month." % remaining_sick_hours))
            else:
                # Calculate pro-rated sick leave allocation for current year
                allocated_hours = self._calculate_pro_rata_allocation(join_date, current_year_start, current_year_end,126)
                self._check_annual_limit(employee_id, leave_type.id, current_year, allocated_hours, number_of_hours)
            # NEW: Check if Sick Leave exceeds 18 hours and requires attachment
            if number_of_hours > 18:
                if not vals.get('leave_attachment'):
                    raise exceptions.ValidationError(_("Attachment is required for Sick Leave exceeding 18 hours."))
        elif leave_type.name == "Short Leave":
            self._check_monthly_limit(employee_id, leave_type.id, start_date, number_of_hours)
            if number_of_hours > 2.5 or number_of_hours < 1:
                raise exceptions.ValidationError("For Short Leave, hours per day must be between 1 and 2.5.")

        elif leave_type.name == "Lieu Leave":
            self._check_duplicate_lieu(employee_id, leave_type.id, date_from)
            lieu_attendance_id = vals.get('lieu_available')  # Get the Many2one field value (ID)
            if lieu_attendance_id:
                lieu_attendance = self.env['hr.attendance'].browse(lieu_attendance_id)  # Retrieve the attendance record
                if lieu_attendance:
                    lieu_attendance.emp_status = 'lieu_applied'
        # Add logic for Earn Leave
        elif leave_type.name == "Earn Leave":
            if days_employed < 365:  # 1 year = 365 days
                raise exceptions.ValidationError(_("You must have a service length of at least 1 year to apply for Earn Leave."))
            total_allocated, entertained, balance = self._calculate_earned_leave(employee_id)
            if number_of_hours > balance:
                raise exceptions.ValidationError(_(
                    "You can only take a maximum of %s hours of Earn Leave." % balance
                ))
        return super(LeaveInherit, self).create(vals)

    def _calculate_pro_rata_allocation(self, join_date, year_start, year_end, full_year_hours):
        """
        Calculate pro-rated leave allocation based on employment period in current year
        """
        if join_date <= year_end:
            # Calculate the number of days from joining date to Dec 31 of current year
            if join_date > year_start:
                # Employee joined during the current year
                days_in_year = (year_end - join_date).days + 1
            else:
                # Employee joined before or at the start of current year
                days_in_year = (year_end - year_start).days + 1

            # Calculate pro-rated leave allocation
            allocated_hours = (days_in_year / 365) * full_year_hours
            return round(allocated_hours, 2)
        else:
            # Employee joined after the current year end - no leave for this year
            return 0

    def _calculate_earned_leave(self, employee):
        """
        Calculates the total allocated earned leave, entertained leave (used), and remaining balance.
        """
        employee = self.env['hr.employee'].browse(employee)
        earned_leave_config = self.env['earned.leave.config'].search([
            ('employee', '=', employee.id),
            ('company_id', '=', employee.company_id.id),
        ], limit=1)
        config_date_to = earned_leave_config.date_to if earned_leave_config else None
        set_value = earned_leave_config.set_value if earned_leave_config else 0
        earn_leave_type = self.env['hr.leave.type'].search([
            ('name', '=', 'Earn Leave'),
            ('company_id', '=', employee.company_id.id),
        ], limit=1)
        # Fetch attendance records
        attendance_domain = [('employee_id', '=', employee.id), ('check_in', '>=', employee.initial_employment_date)]
        attendance_records = self.env['hr.attendance'].search(
            attendance_domain + [('check_in', '<=', fields.Date.today())])
        attendance_records_after_to_date = self.env['hr.attendance'].search(
            attendance_domain + [('check_in', '>=', config_date_to), ('check_in', '<=', fields.Date.today())])
        total_present_days = len(attendance_records)
        total_present_days_after_to_date = len(attendance_records_after_to_date)
        if config_date_to and set_value:
            total_earned_leave_hours_after_to_date = (total_present_days_after_to_date // 18) * 9
            total_earned_leave_hours = set_value + total_earned_leave_hours_after_to_date
        else:
            total_earned_leave_hours = (total_present_days // 18) * 9
        # Calculate entertained (used) leave
        entertained_leave_hours = sum(
            self.env['hr.leave'].search([
                ('employee_id', '=', employee.id),
                ('holiday_status_id', '=', earn_leave_type.id),
                ('state', 'in', ['validate']),
            ]).mapped('number_of_hours_display')
        )
        balance_leave_hours = total_earned_leave_hours - entertained_leave_hours
        return total_earned_leave_hours, entertained_leave_hours, balance_leave_hours

    def _check_annual_limit(self, employee_id, leave_type_id, year, max_hours, number_of_hours):
        """ Check if the annual leave limit for a specific type has been reached """
        leave_taken_hours = sum(
            self.env['hr.leave'].search([
                ('employee_id', '=', employee_id),
                ('holiday_status_id', '=', leave_type_id),
                # ('state', '=', 'validate'),
                ('state', 'not in', ['refuse', 'cancel']),  # Exclude 'refuse' and 'cancel'
                ('request_date_from', '>=', f'{year}-01-01'),
                ('request_date_to', '<=', f'{year}-12-31')
            ]).mapped('number_of_hours_display')
        )
        # raise exceptions.ValidationError(f"Annual limit of {leave_taken_hours} {max_hours} {number_of_hours} hours exceeded for this leave type.")
        print("Leave taken ===============:", leave_taken_hours)
        if leave_taken_hours + number_of_hours > max_hours:
            raise exceptions.ValidationError(f"Annual limit of {max_hours} hours exceeded for this leave type.")

    def _check_monthly_limit(self, employee_id, leave_type_id, start_date, number_of_hours):
        """ Check if the monthly leave limit for Short Leave has been reached """
        month_start = start_date.replace(day=1)
        month_end = start_date.replace(day=28) + timedelta(days=4)  # Ensures the end of the month
        month_end = month_end - timedelta(days=month_end.day)  # End of the current month

        leave_records = self.env['hr.leave'].search([
                ('employee_id', '=', employee_id),
                ('holiday_status_id', '=', leave_type_id),
                ('date_from', '>=', month_start),
                ('date_to', '<=', month_end)
            ])
        # Sum up hours taken for each day and count unique leave days in the month
        daily_hours = {}
        for record in leave_records:
            leave_day = record.date_from.date()
            daily_hours[leave_day] = daily_hours.get(leave_day, 0) + record.number_of_hours_display

        # Check monthly constraints
        if len(daily_hours) >= 2:
            raise exceptions.ValidationError("Monthly limit of 2 days exceeded for Short Leave.")
        if daily_hours.get(start_date, 0) + number_of_hours > 2.5:
            raise exceptions.ValidationError("Daily limit of 2.5 hours exceeded for Short Leave.")

    def _check_duplicate_lieu(self, employee_id, leave_type_id, date_from):
        """ Check if a Lieu Leave has already been applied for the same date or if Lieu is already applied """
        # Check if the requested date has already been marked as lieu_applied
        lieu_applied_count = self.env['hr.attendance'].search_count([
            ('employee_id', '=', employee_id),
            ('emp_status', '=', 'lieu_applied'),
            ('check_in', '>=', fields.Date.from_string(date_from)),
            ('check_in', '<', fields.Date.from_string(date_from))
        ])
        if lieu_applied_count > 0:
            raise exceptions.ValidationError(_("You cannot apply for Lieu Leave on a day that is already marked as lieu_applied."))
        # Check if a Lieu Leave has already been applied for the same date
        if self.search_count([
            ('employee_id', '=', employee_id),
            ('holiday_status_id', '=', leave_type_id),
            ('state', '=', 'validate'),
            ('request_date_from', '=', date_from),
        ]) > 0:
            raise exceptions.ValidationError(_("You cannot apply for Lieu Leave on the same day more than once."))

    def write(self, vals):
        if 'number_of_days' in vals and vals['number_of_days'] > 2 and not self._check_attachments():
            leave_type = self.holiday_status_id
            if leave_type and leave_type.name == 'Sick Leave':
                raise ValidationError(_("You must attach documents when Sick Leave exceeds 2 days."))
        return super(LeaveInherit, self).write(vals)

    def _check_attachments(self, vals=None):
        if vals and 'attachment_ids' in vals:
            # Check attachments from vals during create or update
            attachment_ids = vals.get('attachment_ids')
            if attachment_ids:
                return True
            else:
                return False
        else:
            # Check existing attachments
            if self.env['ir.attachment'].search_count([('res_model', '=', 'hr.leave'), ('res_id', '=', self.id)]) > 0:
                return True
            else:
                return False
    # commented it works for when one approvar is for one role
    def approve_leave_state(self):
        for rec in self:
            # Check if there is any approver line assigned to the employee
            if not rec.employee_id.approver_line_ids:
                raise ValidationError("No approver assigned to the employee.")
            # Find the appropriate approver line where employee_approver matches the current user's employee_id
            user = self.env.user
            emp_id = self.env['hr.employee'].search([('user_id', '=', user.id)], limit=1)
            # user_employee_id = self.env.user.employee_id.id
            matching_approver_line = rec.employee_id.approver_line_ids.filtered(
                lambda line: line.employee_approver.id == emp_id.id)
            # Check if there is a matching approver line
            if matching_approver_line:
                # Check if the matching approver line's state is one of the valid states
                valid_states = ['confirm', 'validate1', 'hr', 'unit', 'management', 'validate', 'refuse']
                if matching_approver_line.state in valid_states:
                    # Update the state of the leave request
                    # rec.state = matching_approver_line.state
                    # Check conditions for specific states
                    if matching_approver_line.state == 'hr':
                        # Move state from 'hr' to 'unit' upon approval
                        rec.state = 'unit'
                    elif matching_approver_line.state == 'validate':
                        # Ensure the current state is either 'unit' or 'management' before moving to 'validate'
                        if rec.state not in ['unit', 'management']:
                            raise ValidationError(
                                _("The leave request cannot be validated without approvals HR.")
                            )
                        rec.state = 'validate'
                    else:
                        # Directly set the state to match the approver's state for other cases
                        rec.state = matching_approver_line.state
                    check_in_updated = False
                    check_out_updated = False
                    if rec.state == 'validate':
                        request_datetime = fields.Datetime.from_string(rec.request_date_from)
                        request_datetime += timedelta(hours=float(rec.request_hour_from))
                        print("request_datetime ", rec.request_hour_from)
                        print("request_time ", rec.request_unit_hours)
                        request_datetime_to = fields.Datetime.from_string(rec.request_date_from)
                        request_datetime_to += timedelta(hours=float(rec.request_hour_to))

                        request_date_only = request_datetime.date()
                        attendance_record = self.env['hr.attendance'].search([
                            ('employee_id', '=', rec.employee_id.id),
                            ('check_in', '>=', request_date_only),
                            ('check_in', '<=', request_date_only)
                        ], limit=1)
                        # Update attendance record if necessary
                        message_parts = [f"State has changed to {rec.state}."]
                        print("check in ", attendance_record.check_in)
                        if attendance_record:
                            try:
                                # Update check_in if it is later than request_datetime_from
                                if rec.request_unit_hours and attendance_record.check_in > request_datetime:
                                    # attendance_record.write({
                                    #     'check_in': request_datetime,
                                    #     'custom_check_in': request_datetime - timedelta(hours=6)
                                    # })
                                    # check_in_updated = True
                                    # Use SQL to update both time fields and emp_status together
                                    query = """
                                                    UPDATE hr_attendance 
                                                    SET check_in = %s,
                                                        custom_check_in = %s,
                                                        emp_status = NULL,
                                                        late_check_in = 0,
                                                        attendance_status = 'device'
                                                    WHERE id = %s
                                                """
                                    self.env.cr.execute(query, (
                                        request_datetime,
                                        request_datetime - timedelta(hours=6),
                                        attendance_record.id
                                    ))
                                    self.env.cr.commit()  # Ensure changes are committed
                                    check_in_updated = True

                                # Update check_out if it is earlier than request_datetime_to
                                if rec.request_unit_hours and attendance_record.check_out < request_datetime_to:
                                    attendance_record.write({
                                        'check_out': request_datetime_to,
                                        'custom_check_out': request_datetime_to - timedelta(hours=6)
                                    })
                                    check_out_updated = True
                            except Exception as e:
                                print(f"Error updating attendance record: {e}")
                    message = _("State has changed to %s") % rec.state
                    if check_in_updated or check_out_updated:
                        message += _(", and attendance times have been updated.")
                    if message:
                        rec.message_post(body=message)
                    return True  # Exit the loop and method if state is updated successfully
                else:
                    raise ValidationError("You are not authorized to approve this leave request.")
            else:
                raise ValidationError("You are not assigned as an approver for this leave request.")
        return True

    # def approve_leave_state(self):
    #     for rec in self:
    #         # Check if the leave is Sick Leave and if attachments are required
    #         if rec.holiday_status_id.name == 'Sick Leave' and rec.number_of_days > 2 and not rec._check_attachments():
    #             raise ValidationError(_("You must attach documents when Sick Leave exceeds 2 days."))
    #
    #         # Check if there is any approver line assigned to the employee
    #         if not rec.employee_id.approver_line_ids:
    #             raise ValidationError("No approver assigned to the employee.")
    #
    #         # Get current user's employee record
    #         user = self.env.user
    #         emp_id = self.env['hr.employee'].search([('user_id', '=', user.id)], limit=1)
    #         if not emp_id:
    #             raise ValidationError(_("Your employee record is not linked to your user account."))
    #
    #         # Find all matching approver lines for current user
    #         matching_approver_lines = rec.employee_id.approver_line_ids.filtered(
    #             lambda line: line.employee_approver.id == emp_id.id)
    #
    #         if not matching_approver_lines:
    #             raise ValidationError("You are not assigned as an approver for this leave request.")
    #
    #         valid_states = ['confirm', 'validate1', 'hr', 'unit', 'management', 'validate', 'refuse']
    #         approved = False
    #         check_in_updated = False
    #         check_out_updated = False
    #
    #         # Sort approver lines by their state importance (highest first)
    #         sorted_approver_lines = matching_approver_lines.sorted(
    #             key=lambda x: valid_states.index(x.state) if x.state in valid_states else len(valid_states),
    #             reverse=True
    #         )
    #
    #         # Process each approver line to find the highest possible state transition
    #         for approver_line in sorted_approver_lines:
    #             if approver_line.state not in valid_states:
    #                 continue
    #
    #             # Check if this approver can approve the current state
    #             if (rec.state in ['draft', 'confirm'] and approver_line.state in ['confirm', 'validate1', 'hr']):
    #                 rec.state = 'validate1'
    #                 approved = True
    #             elif rec.state == 'validate1' and approver_line.state == 'validate1':
    #                 rec.state = 'hr'
    #                 approved = True
    #             elif rec.state == 'hr' and approver_line.state == 'hr':
    #                 rec.state = 'unit'
    #                 approved = True
    #             elif rec.state == 'unit' and approver_line.state in ['unit', 'validate']:
    #                 rec.state = 'validate'
    #                 approved = True
    #             elif rec.state == 'management' and approver_line.state == 'validate':
    #                 rec.state = 'validate'
    #                 approved = True
    #
    #             if approved:
    #                 # Handle attendance updates for validated requests
    #                 if rec.state == 'validate':
    #                     request_datetime = fields.Datetime.from_string(rec.request_date_from)
    #                     request_datetime += timedelta(hours=float(rec.request_hour_from))
    #                     request_datetime_to = fields.Datetime.from_string(rec.request_date_from)
    #                     request_datetime_to += timedelta(hours=float(rec.request_hour_to))
    #
    #                     request_date_only = request_datetime.date()
    #                     attendance_record = self.env['hr.attendance'].search([
    #                         ('employee_id', '=', rec.employee_id.id),
    #                         ('check_in', '>=', request_date_only),
    #                         ('check_in', '<', request_date_only + timedelta(days=1))
    #                     ], limit=1)
    #
    #                     if attendance_record:
    #                         try:
    #                             # Update check_in if needed
    #                             if rec.request_unit_hours and attendance_record.check_in > request_datetime:
    #                                 attendance_record.write({
    #                                     'check_in': request_datetime,
    #                                     'custom_check_in': request_datetime - timedelta(hours=6)
    #                                 })
    #                                 check_in_updated = True
    #
    #                             # Update check_out if needed
    #                             if rec.request_unit_hours and attendance_record.check_out < request_datetime_to:
    #                                 attendance_record.write({
    #                                     'check_out': request_datetime_to,
    #                                     'custom_check_out': request_datetime_to - timedelta(hours=6)
    #                                 })
    #                                 check_out_updated = True
    #                         except Exception as e:
    #                             _logger.error(f"Error updating attendance record: {e}")
    #
    #                 # Post status update message
    #                 message = _("State has changed to %s") % rec.state
    #                 if check_in_updated or check_out_updated:
    #                     message += _(", and attendance times have been updated.")
    #                 rec.message_post(body=message)
    #                 break
    #
    #         if not approved:
    #             raise ValidationError("You are not authorized to approve this leave request at its current state.")
    #
    #     return True

    def _check_approval_update(self, state):
        """ Override to disable approval update validation. """
        pass

    @api.constrains('date_from', 'date_to', 'state', 'employee_id')
    def _check_date(self):
        for holiday in self.filtered('employee_id'):
            # Create the domain for overlapping leaves
            domains = [
                ('date_from', '<', holiday.date_to),
                ('date_to', '>', holiday.date_from),
                ('employee_id', '=', holiday.employee_id.id),
                ('id', '!=', holiday.id),
                ('state', 'not in', ['cancel', 'validate'])
            ]
            overlapping_leaves = self.search(domains)
            if overlapping_leaves:
                raise ValidationError(_('You cannot set 2 times off that overlap on the same day for the same employee.'))


class HrEmployeeBaseInherit(models.AbstractModel):
    _inherit = "hr.employee.base"

    current_leave_state = fields.Selection(
        compute='_compute_leave_status', string="Current Time Off Status",
        selection=[
            ('draft', 'To Submit'),
            ('confirm', 'To Approve'),
            ('validate1', 'Department'),
            ('hr', 'HR'),
            ('unit', 'Unit'),
            ('management', 'Management'),
            ('validate', 'Validated'),
            ('refuse', 'Refused'),
            ('cancel', 'Cancelled')
        ])



class PublicLeave(models.Model):
    _inherit = 'resource.calendar.leaves'

    leave_type = fields.Selection([('public', 'Festival Holiday'), ('executive', 'Executive Order Leave')], string="Leave Type", default='public')
