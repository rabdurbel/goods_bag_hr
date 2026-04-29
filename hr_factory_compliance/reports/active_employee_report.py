from odoo import models, api
from collections import defaultdict
from datetime import date, datetime
import pytz


class EmployeeReport(models.AbstractModel):
    _name = 'report.hr_factory_compliance.employee_analysis_report'
    _description = 'Employee Analysis Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        # Get data from wizard
        if not data:
            data = {}

        company_id = data.get('company_id')
        include_inactive = data.get('include_inactive', False)
        date_from = data.get('date_from')
        date_to = data.get('date_to')

        # Build domain
        domain = [('company_id', '=', company_id)]

        if not include_inactive:
            domain.append(('active_inactive', '=', 'Active'))

        if date_from:
            domain.append(('first_contract_date', '>=', date_from))
        if date_to:
            domain.append(('first_contract_date', '<=', date_to))

        employees = self.env['hr.employee'].search(domain)

        # Get current time
        tz = pytz.timezone(self.env.user.tz or 'UTC')
        current_time = datetime.now(tz).strftime('%Y-%m-%d %H:%M:%S')

        # ========== 1. Age Group Count ==========
        age_groups = defaultdict(int)
        for emp in employees:
            group = emp.get_age_group()
            age_groups[group] += 1

        age_order = ['(Blank)', '18Y-20Y', '20Y-23Y', '24Y-25Y', '26Y-30Y',
                     '31Y-35Y', '36Y-40Y', '41Y-45Y', '45Y Above']
        age_group_list = []
        for group in age_order:
            if group in age_groups:
                age_group_list.append({'name': group, 'count': age_groups[group]})

        # ========== 2. Gender Count ==========
        female_count = len(employees.filtered(lambda e: e.gender == 'female'))
        male_count = len(employees.filtered(lambda e: e.gender == 'male'))

        # ========== 3. Department VA/NVA ==========
        dept_data = defaultdict(lambda: {'va': 0, 'nva': 0})

        for emp in employees:
            dept_name = emp.department_id.name if emp.department_id else 'No Department'
            if emp.direct_indriect == 'VA':
                dept_data[dept_name]['va'] += 1
            elif emp.direct_indriect == 'NVA':
                dept_data[dept_name]['nva'] += 1
            else:
                # Fallback logic based on department name
                va_depts = ['Accounts and Finance', 'HR and Admin', 'IT',
                            'Management', 'Merchandising', 'Quality Assurance']
                if dept_name in va_depts:
                    dept_data[dept_name]['va'] += 1
                else:
                    dept_data[dept_name]['nva'] += 1

        dept_list = [{'name': dept, 'va': data['va'], 'nva': data['nva']}
                     for dept, data in dept_data.items()]
        dept_list.sort(key=lambda x: x['name'])

        # ========== 4. Employee Type ==========
        emp_type_data = defaultdict(lambda: {'male': 0, 'female': 0})

        for emp in employees:
            emp_type_name = emp.emp_type_id.name if emp.emp_type_id else 'No Type'
            if emp.gender == 'male':
                emp_type_data[emp_type_name]['male'] += 1
            else:
                emp_type_data[emp_type_name]['female'] += 1

        emp_type_list = [{'name': type_name, 'male': data['male'], 'female': data['female'],
                          'total': data['male'] + data['female']}
                         for type_name, data in emp_type_data.items()]
        emp_type_list.sort(key=lambda x: x['name'])

        # ========== 5. Job Age Group ==========
        job_age_groups = defaultdict(lambda: {'male': 0, 'female': 0})
        job_age_order = ['(Blank)', '1.0M-3M', '2.3M-6M', '3.6M-1Y',
                         '1.1Y-1.5Y', '1.5Y-2Y', 'Over 2Y']

        for emp in employees:
            group = emp.job_age_display
            if emp.gender == 'male':
                job_age_groups[group]['male'] += 1
            else:
                job_age_groups[group]['female'] += 1

        job_age_list = []
        for group in job_age_order:
            if group in job_age_groups:
                job_age_list.append({
                    'name': group,
                    'male': job_age_groups[group]['male'],
                    'female': job_age_groups[group]['female'],
                    'total': job_age_groups[group]['male'] + job_age_groups[group]['female']
                })

        # ========== 6. Grade-wise ==========
        grade_data = defaultdict(int)
        grade_order = ['N/A', '1', '2', '3', '4', '5', '6', '7']
        for emp in employees:
            grade_data[emp.employee_grade or 'N/A'] += 1

        grade_list = [{'name': grade, 'count': grade_data[grade]}
                      for grade in grade_order if grade in grade_data]

        # ========== 7. Type-wise (EMS/EMW) ==========
        type_name_data = defaultdict(lambda: {'male': 0, 'female': 0})
        for emp in employees:
            type_name = emp.emp_type_name or 'No Type'
            if emp.gender == 'male':
                type_name_data[type_name]['male'] += 1
            else:
                type_name_data[type_name]['female'] += 1

        type_name_list = [{'name': tname, 'male': data['male'], 'female': data['female'],
                           'total': data['male'] + data['female']}
                          for tname, data in type_name_data.items()]

        return {
            'doc_ids': docids,
            'doc_model': 'hr.employee',
            'docs': employees,
            'company_name': self.env['res.company'].browse(company_id).name,
            'age_groups': age_group_list,
            'female_count': female_count,
            'male_count': male_count,
            'total_count': len(employees),
            'departments': dept_list,
            'job_age_groups': job_age_list,
            'emp_types': emp_type_list,
            'grades': grade_list,
            'type_names': type_name_list,
            'date_from': date_from,
            'date_to': date_to,
            'current_time': current_time,
        }