# -*- coding: utf-8 -*-

from odoo import api, models


class UserRole(models.Model):
    _inherit = 'user.role'

    _WB_CATALOG_GROUP_XMLID = 'WB_data_product.group_product_catalog_creator'
    _WB_CATALOG_MANAGED_MODELS = frozenset({
        'internal.category',
        'internal.subcategory',
    })

    def _wb_allow_catalog_delete(self, model):
        """Allow Delete UI action on internal categories/subcategories for authorized catalog users.

        Global role flags like ``hide_delete=True`` on operational roles would
        otherwise hide the Delete action on ``internal.category`` and
        ``internal.subcategory`` even when the user holds
        ``group_product_catalog_creator``. Explicit model-level ``hide.button``
        rules and ``is_readonly`` roles still take precedence.
        """
        if model not in self._WB_CATALOG_MANAGED_MODELS:
            return False
        if not self.env.user.has_group(self._WB_CATALOG_GROUP_XMLID):
            return False
        role_ids = self.sudo().kits_get_active_roles_for_user()
        if any(role.is_readonly for role in role_ids):
            return False
        explicit_hide = self.env['hide.button'].sudo().search_count([
            ('user_role_id', 'in', role_ids.ids),
            ('model_id.model', '=', model),
            ('hide_delete', '=', True),
        ])
        return explicit_hide == 0

    @api.model
    def get_button_hide_rules(self, model):
        result = super().get_button_hide_rules(model)
        if result.get('hide_delete') and self._wb_allow_catalog_delete(model):
            result['hide_delete'] = False
        return result

    @api.model
    def get_hidden_buttons(self, model):
        result = super().get_hidden_buttons(model)
        if result.get('hide_delete') and self._wb_allow_catalog_delete(model):
            result['hide_delete'] = False
        return result
