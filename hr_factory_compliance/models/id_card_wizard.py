from odoo import models, fields, api
from odoo.exceptions import UserError
import base64
import tempfile
import subprocess
import os


class IdCardWizard(models.TransientModel):
    _name = 'id.card.wizard'
    _description = 'ID Card Wizard'

    employee_ids = fields.Many2many('hr.employee', string='Employees', required=True)
    company_id = fields.Many2one('res.company', string='Company',
                                 default=lambda self: self.env.company)

    def action_print_id_card(self):
        """Generate PDF using wkhtmltopdf directly"""
        self.ensure_one()

        if not self.employee_ids:
            raise UserError('Please select at least one employee!')

        html_content = self.generate_html_report()
        pdf_content = self.html_to_pdf(html_content)

        attachment = self.env['ir.attachment'].create({
            'name': 'Employee_ID_Card.pdf',
            'type': 'binary',
            'datas': base64.b64encode(pdf_content),
            'mimetype': 'application/pdf',
        })

        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/%s?download=true' % attachment.id,
            'target': 'self',
        }

    def html_to_pdf(self, html_content):
        """Convert HTML to PDF using wkhtmltopdf"""
        try:
            with tempfile.NamedTemporaryFile(suffix='.html', delete=False) as html_file:
                html_file.write(html_content.encode('utf-8'))
                html_path = html_file.name

            with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as pdf_file:
                pdf_path = pdf_file.name

            cmd = [
                'wkhtmltopdf',
                '--page-size', 'A6',
                '--orientation', 'Landscape',
                '--margin-top', '2',
                '--margin-bottom', '2',
                '--margin-left', '2',
                '--margin-right', '2',
                '--enable-local-file-access',
                html_path,
                pdf_path
            ]

            result = subprocess.run(cmd, capture_output=True, text=True)

            if result.returncode != 0:
                raise UserError(f'wkhtmltopdf error: {result.stderr}')

            with open(pdf_path, 'rb') as f:
                pdf_content = f.read()

            os.unlink(html_path)
            os.unlink(pdf_path)

            return pdf_content

        except Exception as e:
            raise UserError(f'PDF generation error: {str(e)}')

    def generate_html_report(self):
        """Generate HTML report - Exact copy of your PNG design"""
        html = """
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>Employee ID Card</title>
            <style>
                @page {
                    size: A6 landscape;
                    margin: 0;
                }
                * {
                    margin: 0;
                    padding: 0;
                    box-sizing: border-box;
                }
                body {
                    font-family: 'Nikosh', 'Siyam Rupali', 'Kalpurush', 'Arial', sans-serif;
                    background: #fff;
                }
                .id-card {
                    width: 100%;
                    height: 100%;
                    border: 1px solid #000;
                    background: #fff;
                    padding: 8px;
                    page-break-after: always;
                }
                /* Main layout - two columns */
                .row {
                    display: flex;
                    width: 100%;
                }
                .col-left {
                    width: 55%;
                    padding-right: 8px;
                    border-right: 1px dashed #ccc;
                }
                .col-right {
                    width: 45%;
                    padding-left: 8px;
                }
                /* Left side content */
                .info-line {
                    margin-bottom: 6px;
                    font-size: 9px;
                }
                .label {
                    font-weight: bold;
                }
                .address-block {
                    margin: 5px 0;
                }
                .address-item {
                    margin-left: 15px;
                    margin-bottom: 2px;
                    font-size: 9px;
                }
                .phone-line {
                    margin: 8px 0;
                    font-size: 9px;
                }
                .nid-line {
                    margin: 5px 0;
                    font-size: 9px;
                }
                .comment-line {
                    margin-top: 10px;
                    padding-top: 5px;
                    border-top: 1px solid #ddd;
                    font-size: 8px;
                    font-style: italic;
                }
                /* Right side content */
                .company-name {
                    font-weight: bold;
                    font-size: 11px;
                    margin-bottom: 5px;
                    line-height: 1.3;
                }
                .company-address {
                    font-size: 8px;
                    margin: 3px 0;
                    line-height: 1.3;
                }
                .company-phone {
                    font-size: 9px;
                    margin-top: 8px;
                }
                /* Bottom section */
                .bottom-text {
                    margin-top: 10px;
                    padding-top: 5px;
                    border-top: 1px solid #ddd;
                    font-size: 8px;
                    text-align: center;
                    font-style: italic;
                }
                .id-number {
                    text-align: center;
                    font-weight: bold;
                    font-size: 12px;
                    margin-top: 8px;
                    letter-spacing: 2px;
                }
            </style>
        </head>
        <body>
        """

        for employee in self.employee_ids.sudo():
            company = employee.company_id or self.company_id

            # Get values with proper defaults matching your PNG
            blood_group = employee.blood_group or '৪+'
            village = employee.village or ''
            post = employee.post_office or ''
            khana = employee.house_no or ''
            district = employee.district or ''
            phone = employee.mobile_phone or '০১৭৮৩৯৩২০৫'
            nid = employee.nid or ''

            company_name = company.name or 'উত্তর ব্যয়সহ এন্ড এক্সেসরিজ লিঃ'
            company_street = company.street or 'আর এস দাগ নং ২২৩-২২৬'
            company_area = company.city or 'যাদুচর, হেমাস্টার, সাতার, ঢাকা-১৩৪০।'
            company_phone = company.phone or '০১৩২৪৭২৪৬২৪'

            id_number = employee.employee_id_serial or str(employee.id) or '১০৩৩০২'

            html += f"""
            <div class="id-card">
                <div class="row">
                    <!-- Left Column -->
                    <div class="col-left">
                        <div class="info-line">
                            <span class="label">রক্তের ক্ষমতাক্ষণ :</span> {blood_group}
                        </div>

                        <div class="address-block">
                            <div class="label">স্থায়ী ঠিকানা :</div>
                            <div class="address-item">গ্রাম : {village}</div>
                            <div class="address-item">পোস্ট : {post}</div>
                            <div class="address-item">খানা : {khana}</div>
                            <div class="address-item">জেলা : {district}</div>
                        </div>

                        <div class="phone-line">
                            <span class="label">ফোন নং :</span> {phone}
                        </div>

                        <div class="nid-line">
                            <span class="label">জাতীয় পরিষদ :</span> {nid}
                        </div>

                        <div class="comment-line">
                            মোহাদ্দ : অপ্রতিষ্ঠানে চাকুরী থাকা পর্যন্ত
                        </div>
                    </div>

                    <!-- Right Column -->
                    <div class="col-right">
                        <div class="company-name">
                            {company_name}
                        </div>
                        <div class="company-address">
                            প্রতিষ্ঠানের ঠিকানাঃ {company_street}<br/>
                            {company_area}
                        </div>
                        <div class="company-phone">
                            মোবাইল: {company_phone}
                        </div>
                    </div>
                </div>

                <!-- Bottom Section -->
                <div class="bottom-text">
                    উক্ত পরিশোধিত হয়েছিল গেল তথ্যকর্মন কে ব্যস্ত পনা কর্তৃপক্ষকে জানাইতে হয়েছে ।
                </div>

                <div class="id-number">
                    {id_number}
                </div>
            </div>
            """

        html += """
        </body>
        </html>
        """
        return html