from odoo import models, fields, api
import xlsxwriter
import base64
from io import BytesIO
from datetime import datetime, timedelta, date
import xlwt
from calendar import month_name
from calendar import monthrange
from pytz import timezone, UTC
import pytz
import math


class GoodsFactorySalarySheetReports(models.TransientModel):
    _name = "goodsbag.factory.salary.sheet.report.wizard"
    _description = "Goods Bag factory Salary Sheet Reports Wizard"

    mode = fields.Boolean(default=False, string="Single Employee",
                          help="This is toggle button move and on this button for print single employee payslip")
