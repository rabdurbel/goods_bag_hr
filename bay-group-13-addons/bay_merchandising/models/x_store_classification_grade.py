from odoo import api, exceptions, fields, models, _
from odoo.addons.helper import validator

class StoreClassificationGrade(models.Model):
    _name="store.classification.grade"
    
    name=fields.Char(string="Name",size=100,required=True, readonly=True, help="Name can be maximum 100 characters")
    classification_id = fields.Many2one("store.classification", string="Classification",required=True)
    grade_id = fields.Many2one("store.grade", string="Grade",required=True)
    
    @api.onchange('classification_id','grade_id')
    def _onchange_class_grade(self):
        if self.classification_id and self.grade_id:
            name=str(self.grade_id.name).strip()+str(self.classification_id.code).strip()            
            self.name = name
            
    @api.constrains('name')
    def _check_unique_constraint(self):
        msg = "Name"
        envObj=self.env['store.classification.grade']
        conditionList=[('name', '=ilike', self.name)]
        validator.check_duplicate_value(self,envObj,conditionList,msg)
    
    def name_get(self):
        result = []
        for record in self:
            name =record.name + ' ' + '[' + str(record.grade_id.from_value) + '-'+ str(record.grade_id.to_value) + ']' 
            result.append((record.id, name))
        return result
        
    