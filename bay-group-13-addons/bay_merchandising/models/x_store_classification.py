from odoo import api, exceptions, fields, models, _
from odoo.addons.helper import validator

class StoreClassification(models.Model):
    _name="store.classification"
    
    name=fields.Char(string="Name",size=100,required=True, help="Name can be maximum 100 characters")
    code = fields.Char(string="Code", size=1, required = True, help="Code must be 0-9")
    active = fields.Boolean(string="Active", default=True)
    description=fields.Text(string="Description", help="Description can be maximum 300 characters")
    
    
    @api.constrains('description')
    def _check_classification_description_length(self):
        limit=300
        record = self.description
        field_name = "Description"    
        validator._check_length(self,record,limit,field_name)
    
    @api.onchange("name")
    def _onchange_name(self):
        if self.name:        
            self.name = str(self.name).strip()
            
    @api.constrains('name')
    def _check_unique_constraint(self):
        msg = "Classification Name"
        envObj=self.env['store.classification']
        conditionList=[('name', '=ilike', self.name),'|',('active', '=', True),('active', '=', False)]
        validator.check_duplicate_value(self,envObj,conditionList,msg)
    
    @api.onchange("code")
    def _onchange_code(self):
        if self.code:
            if self.code.isdigit() == False:
                self.code = ""
                return  {
                    'warning': {
                        'title': _('Warning'),
                    'message': _('Code must be 0-9!'),
                        }}
            else:
                pass
    
    @api.constrains('code')
    def _check_unique_constraint_code(self):
        msg = "Code"
        envObj=self.env['store.classification']
        conditionList=[('code', '=ilike', self.code),'|',('active', '=', True),('active', '=', False)]
        validator.check_duplicate_value(self,envObj,conditionList,msg)
            