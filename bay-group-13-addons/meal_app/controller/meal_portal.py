from odoo.addons.portal.controllers.portal import CustomerPortal
from odoo.http import request
from odoo import http

class MealPortal(CustomerPortal):

    def _prepare_home_portal_values(self):
        rtn = super(MealPortal, self)._prepare_home_portal_values()
        rtn['meal_counts'] = request.env['meal.meal'].search_count([])
        print("meal=========", rtn)
        return rtn

    @http.route(['/my/meal'], type='http', website=True)
    def mealListView(self, **kw):
        meals = request.env['meal.meal'].search([])
        print(meals)
        return request.render("meal_app.meal_list_view_portal", {'meals': meals})


