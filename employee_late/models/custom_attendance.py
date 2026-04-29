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


class CustomOutPunchTime(models.Model):
    _name = 'custom.out.punch.time'
    _description = "Custom Out Punch Time"
    _rec_name = "company"

    date_from = fields.Date(string="Date From", required=True)
    date_to = fields.Date(string="Date To", required=True)
    out_punch_time = fields.Float(string="Out Punch Time", required=True, help="Custom out punch time in 24-hour format (e.g., 17.5 for 17:30).")
    company = fields.Many2one('res.company', string="Company")

class CustomInPunchTime(models.Model):
    _name = 'custom.in.punch.time'
    _description = "Custom In Punch Time"
    _rec_name = 'company'

    date_from = fields.Date(string="Date From", required=True)
    date_to = fields.Date(string="Date To", required=True)
    in_punch_time = fields.Float(string="In Punch Time", required=True, help="Custom In punch time in 24-hour format (e.g., 17.5 for 17:30).")
    company = fields.Many2one('res.company', string="Company")

class MakeDayHolidayOrWorkDay(models.Model):
    _name = 'custom.day.status'
    _description = "Custom Day Status make a holiday to work day and work day to holiday"
    _rec_name = "day_status"

    date_from = fields.Date(string="Date From", required=True)
    date_to = fields.Date(string="Date To", required=True)
    day_status = fields.Selection([('work_day', 'Work Day'), ('holiday', 'Holiday')], string="Day Status")
    company = fields.Many2one('res.company', string="Company", required=True)
    ot_applied = fields.Boolean(string="OT Applied")


class AbsentStart(models.Model):
    _name = 'absent.start'
    _description = "Absent Start"
    _rec_name = "time"

    time = fields.Float(string="Absent Start Time", required=True, help="Absent start time in 24-hour format (e.g., 9.5 for 9:30).")
    company = fields.Many2one('res.company', string="Company", required=True)

