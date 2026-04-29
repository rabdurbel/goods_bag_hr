from odoo import fields, models, api, _
import requests
import json
import pytz
import datetime
from datetime import datetime, date
from dateutil import parser
from datetime import timedelta
from pytz import timezone


class RealTimeAttendance(models.Model):
    _inherit = 'hr.attendance'
    _description = "Real time attendance data"


    ##Update code for goodsbag

    @api.model
    def get_biotime_data(self):
        api_url = self.env['ir.config_parameter'].sudo().get_param('realtime_attendance.api_url')
        username = self.env['ir.config_parameter'].sudo().get_param('realtime_attendance.username')
        password = self.env['ir.config_parameter'].sudo().get_param('realtime_attendance.password')
        base_url = api_url

        # Calculate the start_time and end_time for the API call
        today = date.today()
        tomorrow = today + timedelta(days=1)
        end_time = tomorrow.strftime("%Y-%m-%d")
        data_url = f'{base_url}/iclock/api/transactions/?start_time={today}&end_time={end_time}'
        print('url', data_url)

        # Initialize an empty list to store all the attendance data
        all_attendance = []

        # Fetch data from all pages
        while data_url:
            response = requests.get(data_url, auth=(username, password))
            attendance_data = response.json()
            # Process the data from the current page
            today_attendance = [
                att for att in attendance_data["data"]
                if datetime.strptime(att["punch_time"], "%Y-%m-%d %H:%M:%S").date() == today
            ]
            all_attendance.extend(today_attendance)
            # Check if there are more pages
            data_url = attendance_data.get("next")

        print("today_attendance", all_attendance)

        for attendance in all_attendance:
            emp_code = attendance["emp_code"]
            punch_time = datetime.strptime(attendance["punch_time"], "%Y-%m-%d %H:%M:%S")
            print("punch_time ", punch_time)

            # Find the employee based on emp_code - OR logic ব্যবহার করে দুটি ফিল্ড চেক করবে
            employee = self.env['hr.employee'].search([
                '|',  # OR অপারেটর
                ('empployee_id', '=', emp_code),
                ('employee_id_serial', '=', emp_code)
            ], limit=1)

            if not employee:
                # Handle the case when the employee is not found (optional)
                print(
                    f"Employee not found for emp_code: {emp_code} (checked both employee_id and employee_id_serial fields)")
                continue  # Skip this attendance record and proceed to the next one

            print(f"Employee found: {employee.name} (ID: {employee.id}) using emp_code: {emp_code}")

            # Find the attendance record for the current date and employee
            existing_attendance = self.env['hr.attendance'].search([
                ('employee_id', '=', employee.id),
                ('check_in', '>=', today),
                ('check_in', '<', today + timedelta(days=1)),
            ], limit=1)

            print("existing_attendance", existing_attendance, punch_time)
            if existing_attendance:
                print("existing_attendance.check_in", existing_attendance.check_in)

            # Create or update the attendance record
            if not existing_attendance:
                self.env['hr.attendance'].create({
                    'employee_id': employee.id,
                    'check_in': punch_time,
                    'check_out': punch_time,
                })
                print(f"New attendance created for employee: {employee.name}")
            elif punch_time > existing_attendance.check_in:
                try:
                    existing_attendance.write({'custom_check_out': punch_time - timedelta(hours=6)})
                    print('Record updated successfully.')
                except Exception as e:
                    print(f'Error updating record: {e}')




    # previous perfect code

    # @api.model
    # def get_biotime_data(self):
    #     api_url = self.env['ir.config_parameter'].sudo().get_param('realtime_attendance.api_url')
    #     username = self.env['ir.config_parameter'].sudo().get_param('realtime_attendance.username')
    #     password = self.env['ir.config_parameter'].sudo().get_param('realtime_attendance.password')
    #     base_url = api_url
    #     # Calculate the start_time and end_time for the API call
    #     today = date.today()
    #     tomorrow = today + timedelta(days=1)
    #     end_time = tomorrow.strftime("%Y-%m-%d")
    #     data_url = f'{base_url}/iclock/api/transactions/?start_time={today}&end_time={end_time}'
    #     print('url', data_url)
    #     # Initialize an empty list to store all the attendance data
    #     all_attendance = []
    #
    #     # Fetch data from all pages
    #     while data_url:
    #         response = requests.get(data_url, auth=(username, password))
    #         attendance_data = response.json()
    #         # Process the data from the current page
    #         today_attendance = [
    #             att for att in attendance_data["data"]
    #             if datetime.strptime(att["punch_time"], "%Y-%m-%d %H:%M:%S").date() == today
    #         ]
    #         all_attendance.extend(today_attendance)
    #         # Check if there are more pages
    #         data_url = attendance_data.get("next")
    #     print("today_attendance", all_attendance)
    #     for attendance in all_attendance:
    #             emp_code = attendance["emp_code"]
    #             punch_time = datetime.strptime(attendance["punch_time"], "%Y-%m-%d %H:%M:%S")
    #             print("punch_time ", punch_time)
    #             # Find the employee based on emp_code
    #             employee = self.env['hr.employee'].search([('employee_id_serial', '=', emp_code)], limit=1)
    #             if not employee:
    #                 # Handle the case when the employee is not found (optional)
    #                 print("Employee not found for emp_code:", emp_code)
    #                 continue  # Skip this attendance record and proceed to the next one
    #             # Find the attendance record for the current date and employee
    #             existing_attendance = self.env['hr.attendance'].search([
    #                 ('employee_id', '=', employee.id),
    #                 ('check_in', '>=', today),
    #                 ('check_in', '<', today + timedelta(days=1)),
    #             ], limit=1)
    #             print("existing_attendance", existing_attendance, punch_time, existing_attendance.check_in)
    #             # Create or update the attendance record
    #             if not existing_attendance:
    #                 self.env['hr.attendance'].create({
    #                     'employee_id': employee.id,
    #                     # 'check_in': punch_time - timedelta(hours=6),
    #                     # 'check_out': punch_time - timedelta(hours=6),
    #                     'check_in': punch_time,
    #                     'check_out': punch_time,
    #                 })
    #             elif punch_time > existing_attendance.check_in:
    #                 # existing_attendance.write({'check_out': punch_time})
    #                 try:
    #                     existing_attendance.write({'custom_check_out': punch_time - timedelta(hours=6)})
    #                     print('Record updated successfully.')
    #                 except Exception as e:
    #                     print(f'Error updating record: {e}')

    # @api.model
    # def get_biotime_data(self):
    #     api_url = self.env['ir.config_parameter'].sudo().get_param('realtime_attendance.api_url')
    #     username = self.env['ir.config_parameter'].sudo().get_param('realtime_attendance.username')
    #     password = self.env['ir.config_parameter'].sudo().get_param('realtime_attendance.password')
    #     base_url = api_url
    #     # Calculate the start_time and end_time for the API call
    #     today = date.today()
    #     previous_day = today - timedelta(days=1)
    #     start_time = previous_day.strftime("%Y-%m-%d")
    #     end_time = today.strftime("%Y-%m-%d")
    #     # data_url = f'{base_url}/iclock/api/transactions/'
    #     data_url = f'{base_url}/iclock/api/transactions/?start_time={start_time}&end_time={end_time}'
    #     print("data_url", data_url)
    #     # Fetch the first page data
    #     response = requests.get(data_url, auth=(username, password))
    #     attendance_data = response.json()
    #     print("attendance_data", attendance_data)
    #     # Process the first page data
    #     today = date.today()
    #     print("today", today)
    #     today_attendance = [
    #         att for att in attendance_data["data"]
    #         if datetime.strptime(att["punch_time"], "%Y-%m-%d %H:%M:%S").date() == today
    #     ]
    #     # Check if there are more pages
    #     next_url = attendance_data.get("next")
    #     while next_url:
    #         response = requests.get(next_url, auth=(username, password))
    #         attendance_data = response.json()
    #
    #         # Process the data from the current page
    #         today_attendance.extend([
    #             att for att in attendance_data["data"]
    #             if datetime.strptime(att["punch_time"], "%Y-%m-%d %H:%M:%S").date() == today
    #         ])
    #
    #         # Check if there are more pages
    #         next_url = attendance_data.get("next")
    #     print("today_attendance", today_attendance)
    #     for attendance in today_attendance:
    #         emp_code = attendance["emp_code"]
    #         punch_time = datetime.strptime(attendance["punch_time"], "%Y-%m-%d %H:%M:%S")
    #         # Find the employee based on emp_code
    #         employee = self.env['hr.employee'].search([('employee_id_serial', '=', emp_code)], limit=1)
    #         if not employee:
    #             # Handle the case when the employee is not found (optional)
    #             print("Employee not found for emp_code:", emp_code)
    #             continue  # Skip this attendance record and proceed to the next one
    #         # Find the attendance record for the current date and employee
    #         existing_attendance = self.env['hr.attendance'].search([
    #             ('employee_id', '=', employee.id),
    #             ('check_in', '>=', today),
    #             ('check_in', '<', today + timedelta(days=1)),
    #         ], limit=1)
    #         print("existing_attendance", existing_attendance, punch_time, existing_attendance.check_in)
    #         # Create or update the attendance record
    #         if not existing_attendance:
    #             self.env['hr.attendance'].create({
    #                 'employee_id': employee.id,
    #                 'check_in': punch_time - timedelta(hours=6),
    #                 'check_out': punch_time - timedelta(hours=6),
    #             })
    #         elif punch_time > existing_attendance.check_in:
    #             existing_attendance.write({'check_out': punch_time - timedelta(hours=6)})


