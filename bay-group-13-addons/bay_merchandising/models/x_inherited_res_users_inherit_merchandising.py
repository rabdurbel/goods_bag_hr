from odoo import api, exceptions, fields, models ,_
from odoo.addons.helper import validator
class InheritResUsers(models.Model):
    _inherit = "res.users"
    
    sales_man_serial = fields.Integer(default=0)
    
    
    @api.onchange("sales_man_serial")
    def _onchange_sales_man_value(self):
        length = 2
        if len(str(self.sales_man_serial)) > length:
            field_name = "Sales man serial"
            sales_man_serial_numb = self.sales_man_serial
            self.sales_man_serial = validator._check_integer(self, sales_man_serial_numb, length)
            
            return validator._get_number_length_warning_msg(self, field_name, length)
        
    
    
        