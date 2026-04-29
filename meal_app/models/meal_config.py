from odoo import models, fields, api


class MealConfig(models.Model):
    _name = 'meal.config'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Meal Configuration'
    _rec_name = 'meal_month'

    canteen = fields.Many2one('canteen.canteen', string='Canteen', required=True, tracking=True)
    meal_month = fields.Date(string='Meal Month', required=True, tracking=True)
    meal_rate = fields.Float(string='Meal Price', required=True, tracking=True)
    employee_rate = fields.Float(string='Employee Contribution', required=True, tracking=True)
    company_rate = fields.Float(string='Company Contribution', required=True, tracking=True)
    canteen = fields.Many2one('canteen.canteen', string='Canteen', required=True, tracking=True)




class Canteen(models.Model):
    _name = 'canteen.canteen'
    _description = "Canteen"
    _rec_name = "name"

    name = fields.Char(string="Canteen Name", required=True)