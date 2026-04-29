# -*- coding: utf-8 -*-
# from odoo import http


# class BayHrEmployeeTravelling(http.Controller):
#     @http.route('/bay_hr_employee_travelling/bay_hr_employee_travelling/', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/bay_hr_employee_travelling/bay_hr_employee_travelling/objects/', auth='public')
#     def list(self, **kw):
#         return http.request.render('bay_hr_employee_travelling.listing', {
#             'root': '/bay_hr_employee_travelling/bay_hr_employee_travelling',
#             'objects': http.request.env['bay_hr_employee_travelling.bay_hr_employee_travelling'].search([]),
#         })

#     @http.route('/bay_hr_employee_travelling/bay_hr_employee_travelling/objects/<model("bay_hr_employee_travelling.bay_hr_employee_travelling"):obj>/', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('bay_hr_employee_travelling.object', {
#             'object': obj
#         })
