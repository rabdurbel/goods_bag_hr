from odoo import api, fields, models, _
from odoo.addons.helper import validator

class SupplierSource(models.Model):
    _name="supplier.source"
    
    name=fields.Char(string="Name",size=100,required=True, help="Name can be maximum 100 characters")
    code = fields.Char(string="Code", size=1, required = True, help="Code must be 0-9")
    active=fields.Boolean(string="Active", default=True)
    description=fields.Text(string="Description", help="Description can be maximum 300 characters")
    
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
        
    @api.multi
    @api.constrains('description')
    def _check_source_description_length(self):
        limit=300
        record = self.description
        field_name = "Description"    
        validator._check_length(self,record,limit,field_name)
        
    @api.onchange("name")
    def _onchange_name(self):
        if self.name:        
            self.name = str(self.name).strip()
        
    @api.multi
    @api.constrains('name','code')
    def _check_unique_constraint(self):        
        msg1 = "Source Name"    
        msg2 = "Source Code"
        envObj=self.env['supplier.source']
        
        conditionList1=[('name', '=ilike', self.name),'|',('active', '=', True),('active', '=', False)]
        conditionList2=[('code', '=ilike', self.code),'|',('active', '=', True),('active', '=', False)]
        
        validator.check_duplicate_value(self,envObj,conditionList1,msg1)
        validator.check_duplicate_value(self,envObj,conditionList2,msg2)

    