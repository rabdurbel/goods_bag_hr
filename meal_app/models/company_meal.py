from odoo import models, fields, api
import requests
import json
import logging
from datetime import datetime

_logger = logging.getLogger(__name__)

class CompanyMeal(models.Model):
    _name = 'company.meal'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Company Meal'
    _order = 'id desc'  # Default ordering

    company_name = fields.Many2one('res.company', string="Company", required=True, tracking=True)
    meal_date = fields.Date(string="Meal Date", required=True, default=fields.Date.context_today, tracking=True)
    meal_qty = fields.Integer(string="Meal Qty", required=True, tracking=True)
    per_meal_cost = fields.Float(string="Per Meal Cost", required=True, tracking=True)
    meal_cost = fields.Float(string="Total Cost", tracking=True)
    company_contribution = fields.Float(string="Company Contribution", tracking=True)
    token_printed = fields.Boolean(string="Token Printed", default=False, tracking=True)

    @api.onchange('meal_qty', 'per_meal_cost')
    def _onchange_meal_cost(self):
        """Calculate total meal cost when quantity or per meal cost changes"""
        for record in self:
            record.meal_cost = record.meal_qty * record.per_meal_cost

    def _get_printer_config(self):
        """Get printer configuration from system parameters or default values"""
        config_param = self.env['ir.config_parameter'].sudo()
        return {
            'printer_ip': config_param.get_param('meal.printer_ip', '172.16.2.23'),
            'organization': config_param.get_param('meal.organization', 'Bayemporium Ltd'),
            'printer_service_url': config_param.get_param('meal.printer_service_url', 'http://localhost:8088')
        }

    def _print_single_token(self, token_number, total_tokens):
        """Print a single meal token"""
        try:
            config = self._get_printer_config()
            
            # Prepare token data
            token_data = {
                'company_name': self.company_name.name,
                'meal_date': self.meal_date.strftime('%d-%b-%Y'),
                'token_number': token_number,
                'total_tokens': total_tokens,
                'per_meal_cost': self.per_meal_cost,
                'meal_cost': self.meal_cost,
                'company_contribution': self.company_contribution,
                'issued_time': datetime.now().strftime('%I:%M %p'),
                'organization': config['organization']
            }
            
            # Print using ESC/POS or fallback method
            return self._send_to_printer(token_data, config)
            
        except Exception as e:
            _logger.error(f"Error printing token {token_number}: {str(e)}")
            return False

    def _send_to_printer(self, token_data, config):
        """Send token data to printer service or print directly"""
        try:
            # Try to use the printer service if available
            printer_service_url = config.get('printer_service_url')
            if printer_service_url:
                response = requests.post(
                    f"{printer_service_url}/print_company_token",
                    json=token_data,
                    timeout=10
                )
                if response.status_code == 200:
                    return True
            
            # Fallback to direct printer connection
            return self._print_direct(token_data, config)
            
        except Exception as e:
            _logger.error(f"Error sending to printer service: {str(e)}")
            return self._print_direct(token_data, config)

    def _print_direct(self, token_data, config):
        """Direct printer connection fallback"""
        try:
            from escpos.printer import Network
            
            printer = Network(config['printer_ip'])
            
            # Print header
            printer.set(align='center', bold=True, width=2, height=2)
            printer.text(f"{token_data['organization']}\n")
            printer.text("\n")

            # Print details
            printer.set(align='left', bold=False, width=1, height=1)
            printer.text("================================\n")
            printer.text("       COMPANY MEAL TOKEN\n")
            printer.text("================================\n")
            printer.text(f"Company  : {token_data['company_name']}\n")
            printer.text(f"Date     : {token_data['meal_date']}\n")
            printer.text(f"Token    : {token_data['token_number']}/{token_data['total_tokens']}\n")
            printer.text(f"Cost     : ${token_data['per_meal_cost']:.2f}\n")
            if token_data['company_contribution'] > 0:
                printer.text(f"Subsidy  : ${token_data['company_contribution']:.2f}\n")
            printer.text("================================\n")
            
            # Center align footer
            printer.set(align='center', bold=True, width=1, height=1)
            printer.text("Thank You!\n")
            printer.text("🍽️ MEAL TOKEN 🍽️\n")
            printer.text("\n")
            
            # Add validity info
            printer.set(align='center', bold=False, width=1, height=1)
            printer.text("Valid for today only\n")
            printer.text(f"Issued: {token_data['issued_time']}\n")
            printer.text("\n\n")

            printer.cut()
            return True
            
        except Exception as e:
            _logger.error(f"Direct print error: {str(e)}")
            return False

    def action_print_tokens(self):
        """Print meal tokens based on meal_qty"""
        if self.meal_qty <= 0:
            raise UserError("Meal quantity must be greater than 0")
        
        if self.token_printed:
            raise UserError("Tokens have already been printed for this record")
        
        success_count = 0
        total_tokens = self.meal_qty
        
        # Print each token
        for token_num in range(1, total_tokens + 1):
            if self._print_single_token(token_num, total_tokens):
                success_count += 1
            else:
                _logger.warning(f"Failed to print token {token_num} of {total_tokens}")
        
        # Update token_printed status if at least one token was printed successfully
        if success_count > 0:
            self.write({
                'token_printed': True
            })
            
            # Post message to chatter
            self.message_post(
                body=f"Successfully printed {success_count} out of {total_tokens} meal tokens.",
                message_type='notification'
            )
            
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'Success!',
                    'message': f'Successfully printed {success_count} out of {total_tokens} tokens.',
                    'type': 'success',
                    'sticky': False,
                }
            }
        else:
            raise UserError(f"Failed to print any tokens. Please check printer connection.")

    def action_reset_print_status(self):
        """Reset token printed status (for testing or reprinting)"""
        self.write({'token_printed': False})
        self.message_post(
            body="Token print status has been reset. Tokens can be printed again.",
            message_type='notification'
        )
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Reset Complete',
                'message': 'Token print status has been reset.',
                'type': 'success',
                'sticky': False,
            }
        }

    @api.model
    def create(self, vals):
        """Override create to calculate meal_cost automatically"""
        if 'meal_qty' in vals and 'per_meal_cost' in vals:
            vals['meal_cost'] = vals['meal_qty'] * vals['per_meal_cost']
        return super(CompanyMeal, self).create(vals)

    def write(self, vals):
        """Override write to recalculate meal_cost if needed"""
        if 'meal_qty' in vals or 'per_meal_cost' in vals:
            for record in self:
                qty = vals.get('meal_qty', record.meal_qty)
                cost = vals.get('per_meal_cost', record.per_meal_cost)
                vals['meal_cost'] = qty * cost
        return super(CompanyMeal, self).write(vals)

