from odoo import api, fields, models
from odoo.addons.helper import validator

class District(models.Model):
    _name="district"
    
    name=fields.Char(string="Name", required=True, size=100, help="Name can be maximum 100 characters")
    country_id=fields.Many2one("res.country", string="Country")
    division_id=fields.Many2one("division", string="Division")
    thana_ids = fields.One2many('district.thana', 'district_id', string="District")
    
    @api.onchange('country_id')
    def _onchange_country(self):
        self.division_id = False
        
    @api.onchange('division_id')
    def _onchange_division(self):
        self.name = False
        
    @api.onchange("name")
    def _onchange_name(self):
        if self.name:        
            self.name = str(self.name).strip()
    
    @api.constrains('name')
    def _check_unique_constraint(self):        
        msg = "District Name of the division"
        envObj=self.env['district']
        conditionList=[('country_id', '=', self.country_id.id),('division_id', '=', self.division_id.id),('name', '=ilike', self.name)]
        validator.check_duplicate_value(self,envObj,conditionList,msg)
    