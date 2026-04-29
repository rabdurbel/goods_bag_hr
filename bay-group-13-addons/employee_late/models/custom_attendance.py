from odoo import models, fields, api
import requests
import http.client
# from zk import ZK, const
# from pyzkaccess import ZKAccess
import json
import sys
import os


class HrAttendanceCustom(models.Model):
    _name = 'custom.attendance'
    _description = "custom.attendance for sick leave and others"

    employee = fields.Many2one('hr.employee', string="Employee")
    date_time = fields.Datetime(string="Date")
    emp_status = fields.Selection([('sick_leave', 'Sick Leave'), ('others', 'others')], string="Status")
    comment = fields.Char(string="Comment")

    # def attendance_data_get(self):
    #     conn = pyodbc.connect(r'Driver={Microsoft Access Driver (*.mdb, *.accdb)};DBQ=172.16.0.42.accdb;')
    #     # Create a cursor object
    #     cursor = conn.cursor()
    #     # Execute a SQL query to retrieve data
    #     cursor.execute('SELECT * FROM your_table')
    #     # Fetch the results as a list of tuples
    #     results = cursor.fetchall()
    #     # Process the results
    #     for row in results:
    #         print(row)
    #     # Close the database connection
    #     conn.close()
        # conn = None
        # zk = ZK('172.16.0.51', port=4370)
        # try:
        #     conn = zk.connect()
        #     print("Successfully connected to the device!", conn)
        #     conn.disable_device()
        #     print('Firmware Version: : {}'.format(conn.get_firmware_version()))
        #     users = conn.get_users()
        #     print("users", users)
        # except Exception as e:
        #     print("Failed to connect to the device:", e)
