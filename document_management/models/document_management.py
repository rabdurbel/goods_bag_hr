from email.policy import default
import os
from odoo import models, fields, api
from odoo.exceptions import UserError, ValidationError
from io import BytesIO
import zipfile



class DocumentType(models.Model):
    _name = 'custom.document.type'
    _description = 'Document Type'
    _rec_name = 'name'

    name = fields.Char(string='Type Name', required=True)
    sub_type_ids = fields.One2many('custom.document.sub.type', 'type_id', string='Subtypes')

class DocumentSubType(models.Model):
    _name = 'custom.document.sub.type'
    _description = 'Document Subtype'

    name = fields.Char(string='Subtype Name', required=True)
    type_id = fields.Many2one('custom.document.type', string='Type', required=True)

class DocumentSubTypeTwo(models.Model):
    _name = 'custom.document.sub.type.two'
    _description = 'Document Subtype Two'

    name = fields.Char(string='Subtype Name', required=True)
    type_id = fields.Many2one('custom.document.sub.type', string='Type', required=True)

class Document(models.Model):
    _name = 'custom.document.management'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Document Management'
    _rec_name = "name"

    name = fields.Char(string='Document Name', required=True, tracking=True)
    type_id = fields.Many2one('custom.document.type', string='Type', required=True)
    sub_type_id = fields.Many2one('custom.document.sub.type', string='Subtype', domain="[('type_id', '=', type_id)]", ondelete='cascade')
    sub_type__two_id = fields.Many2one('custom.document.sub.type.two', string='Secondary Subtype', domain="[('type_id', '=', type_id)]",
                                  ondelete='cascade')
    description = fields.Text(string='Description')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('done', 'Done')
    ], string='Status', default='draft', tracking=True)
    importance = fields.Selection([
        ('normal', 'Normal'),
        ('medium', 'Medium'),
        ('high', 'High')
    ], string='Importance', default='normal')
    upload_date = fields.Date(string='Date Posted', default=fields.Date.context_today)
    uploaded_by = fields.Many2one('hr.employee', string='Uploaded By', required=True,
                                  default=lambda self: self.env.user.employee_ids and self.env.user.employee_ids[0].id or False,)
    accessible_by = fields.Many2many('hr.employee', string='Accessible By')
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    document_line_ids = fields.One2many('custom.document.line', 'document_id', string='Document Lines')

    def _get_current_user_employee(self):
        """ Returns the employee linked to the current user """
        user = self.env.user
        employee = self.env['hr.employee'].search([('user_id', '=', user.id)], limit=1)
        return employee.id if employee else False

    @api.model
    def create(self, vals):
        document = super(Document, self).create(vals)
        if document.accessible_by:
            employees = ', '.join(document.accessible_by.mapped('name'))
            document.message_post(body=f"Document is accessible by: {employees}")
        return document

    def action_mark_done(self):
        for record in self:
            record.state = 'done'

    def action_reset_to_draft(self):
        for record in self:
            record.state = 'draft'

class DocumentLine(models.Model):
    _name = 'custom.document.line'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Document line'
    _rec_name = "name"

    name = fields.Char(string='Name', required=True, tracking=True)
    document_id = fields.Many2one('custom.document.management', string='Document', required=True, ondelete='cascade')
    attachment = fields.Binary(string='Attachment', attachment=True)

    MAX_FILE_SIZE = 15 * 1024 * 1024  # 5MB in bytes

    def _get_file_size(self, attachment):
        """Calculate approximate file size in bytes from base64 attachment"""
        return len(attachment) * 3 / 4  # Base64 to bytes conversion

    def _compress_attachment(self, filename, file_data):
        """Compress file data into a ZIP archive"""
        try:
            zip_buffer = BytesIO()
            with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                zip_file.writestr(filename, file_data)
            zip_buffer.seek(0)
            return zip_buffer.read()
        except Exception as e:
            raise ValidationError(f"Error compressing file: {str(e)}")

    @api.constrains('attachment')
    def _check_attachment_size(self):
        for line in self:
            if line.attachment:
                file_size = self._get_file_size(line.attachment)
                if file_size > self.MAX_FILE_SIZE:
                    raise ValidationError(
                        f"File size ({file_size/1024/1024:.2f}MB) exceeds maximum allowed size of 2MB. "
                        "Please compress the file before uploading."
                    )

    @api.model
    def create(self, vals):
        if vals.get('attachment'):
            file_size = self._get_file_size(vals['attachment'])
            if file_size > self.MAX_FILE_SIZE:
                original_name = vals.get('name', 'document')
                # vals['attachment'] = self._compress_attachment(original_name, vals['attachment'])
                vals['name'] = f"{original_name}.zip"
        return super().create(vals)

    def write(self, vals):
        if vals.get('attachment'):
            file_size = self._get_file_size(vals['attachment'])
            if file_size > self.MAX_FILE_SIZE:
                original_name = vals.get('name', self.name or 'document')
                # vals['attachment'] = self._compress_attachment(original_name, vals['attachment'])
                vals['name'] = f"{original_name}.zip"
        return super().write(vals)