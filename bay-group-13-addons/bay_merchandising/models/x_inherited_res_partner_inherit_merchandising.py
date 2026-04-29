from odoo import api,exceptions, fields, models , _
from odoo.addons.helper import validator
from odoo.exceptions import UserError
from odoo.osv.expression import get_unaccent_wrapper

class InheritResPartner(models.Model):
    _inherit = "res.partner"
    
    name = fields.Char(string="Name", size=100, help="Name can be maximum 100 characters")
    short_code = fields.Char(string="Short Code", size=2, copy=False, help="Short Code can be maximum 2 characters")
    
    supplier_type_id = fields.Many2one("supplier.type",string="Type")
    supplier_source_id = fields.Many2one("supplier.source", string="Source")
    supplier_grade_id = fields.Many2one("supplier.grade", string="Grade")
    #supplier_speciality_id = fields.Many2one("supplier.speciality", string="Specialty")
    cemented = fields.Boolean(string="Cem")
    pu = fields.Boolean(string="PU")
    dip = fields.Boolean(string="DIP") 
    eva = fields.Boolean(string="EVA")     
    men = fields.Boolean(string="Men")
    ladies = fields.Boolean(string="Lady")
    children = fields.Boolean(string="Child") 
    nft = fields.Boolean(string="NFT")     
    tin_number = fields.Char(string="TIN Number", size=50)
    vat_number = fields.Char(string="VAT Number", size=50)
    supplier_capacity = fields.Integer(size=4, help="Capacity can be maximum 4 digits")
    #supplier_capacity_id = fields.Many2one("supplier.capacity", string="Capacity")
    credit_days = fields.Integer(string="Credit Days", size=4)
    email=fields.Char(size=50)
    attachement_file_ids = fields.Many2many('ir.attachment', 'res_partner_ir_attachments_rel', 'res_id', 'attachment_id', 'Attachments', help="Attach files")
    #attachement_file_ids = fields.Many2many('ir.attachment', 'class_ir_attachments_rel', 'class_id', 'attachment_id', 'Attachments', help="Attach files")
    
    #attachment_ids = fields.One2many('ir.attachment', 'res_id', string='Attachments')
        
    @api.onchange("supplier_capacity")
    def _onchange_supplier_capacity(self):
        length=4
        if len(str(self.supplier_capacity)) > length:
            field_name="Capacity"
            supplier_capacity = self.supplier_capacity
            self.supplier_capacity = validator._check_integer(self,supplier_capacity,length)
            return   {
                    'warning': {
                        'title': _('Warning'),
                    'message': _('%s can be maximum %d digits!'%(field_name,length)),
                        }}

    @api.multi
    @api.constrains('supplier_capacity')
    def _check_supplier_capacity(self):
        if self.supplier_capacity < 0:
            raise exceptions.ValidationError(_('Shoe Pair should be positive number!'))

    @api.onchange("credit_days")
    def _onchange_credit_days(self):
        length=4
        if len(str(self.credit_days)) > length:
            field_name="Credit Days"
            credit_days = self.credit_days
            self.credit_days = validator._check_integer(self,credit_days,length)
            return   {
                    'warning': {
                        'title': _('Warning'),
                    'message': _('%s can not be more than %d digits!'%(field_name,length)),
                        }}
            
    @api.multi
    @api.constrains('credit_days')
    def _check_credit_days(self):
        if self.credit_days < 0:
            raise exceptions.ValidationError(_('Credit Days should be positive number!'))
            
    @api.one
    @api.constrains('email')
    def _check_email_validation(self):
        if self.email:
            msg = ""
            validator._validate_email(self, self.email, msg)
    
    @api.one
    @api.constrains('website')
    def _check_url(self):
        if self.website:
            msg = "Website"
            validator._validate_url(self, self.website, msg)
         

    @api.one
    @api.constrains('child_ids')
    def _check_contact_email_validation(self):
        if self.child_ids:
            msg = "Contact "
            for line in self.child_ids:
                if line.email:
                    validator._validate_email(self, line.email, msg)

                    
            
    @api.one
    @api.constrains('phone', 'mobile', 'fax')
    def _check_phone_validation(self): 
        if self.phone:
            msg = "Phone Number "
            validator._valid_phone_number(self, self.phone, msg)
        if self.mobile:
            msg = "Mobile Number "
            validator._valid_phone_number(self, self.mobile, msg)
        if self.fax:
            msg = "Fax Number "
            validator._valid_phone_number(self, self.fax, msg)
            
            
    @api.multi
    @api.constrains('short_code')
    def _check_unique_constraint(self):
        
        msg = "Short Code"
        
        envObj = self.env['res.partner']
        conditionList = [('short_code', '=ilike', self.short_code)]
        
        validator.check_duplicate_value(self, envObj, conditionList, msg)

    @api.multi
    def name_get(self):
        res = []
        for partner in self:
            if partner.short_code:
                name = str(partner.short_code)+' - ' + str(partner.name)
            else:
                name = partner.name or ""
            if partner.company_name or partner.parent_id:
                if not name and partner.type in ['invoice', 'delivery', 'other']:
                    name = dict(self.fields_get(['type'])['type']['selection'])[partner.type]
                if not partner.is_company:
                    name = "%s, %s" % (partner.commercial_company_name or partner.parent_id.name, name)
            if self._context.get('show_address_only'):
                name = partner._display_address(without_company=True)
            if self._context.get('show_address'):
                name = name + "\n" + partner._display_address(without_company=True)
            name = name.replace('\n\n', '\n')
            name = name.replace('\n\n', '\n')
            if self._context.get('show_email') and partner.email:
                name = "%s <%s>" % (name, partner.email)
            if self._context.get('html_format'):
                name = name.replace('\n', '<br/>')
            res.append((partner.id, name))
        return res

    
