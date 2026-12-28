# -*- coding: utf-8 -*-

from odoo import api, models, _
from odoo.exceptions import AccessError


class ProductCategory(models.Model):
    _inherit = 'product.category'

    _CATALOG_GROUP_XMLID = 'WB_data_product.group_product_catalog_creator'
    _CATALOG_ROLE_NAME = 'CAT Administrador de Catálogos de Producto'
    _CATALOG_ALLOWED_LOGINS = (
        'admin',
        'armando.hernandez@somos-reyes.com',
        'demian@wonderbrands.co',
        'will@wonderbrands.co',
    )
    _CATALOG_ROLE_INIT_PARAM = 'wb_data_product.catalog_role_initialized'

    def _check_catalog_manager_access(self, operation):
        """Restrict create/write/unlink on product.category to authorized catalog users."""
        if self.env.su:
            return
        if not self.env.user.has_group(self._CATALOG_GROUP_XMLID):
            raise AccessError(
                _(
                    "No tienes permisos para %s categorías de producto. "
                    "Solo usuarios autorizados del catálogo pueden realizar esta acción."
                )
                % operation
            )

    @api.model_create_multi
    def create(self, vals_list):
        self._check_catalog_manager_access(_("crear"))
        return super().create(vals_list)

    def write(self, vals):
        self._check_catalog_manager_access(_("editar"))
        return super().write(vals)

    def unlink(self):
        self._check_catalog_manager_access(_("eliminar"))
        return super().unlink()

    @api.model
    def _wb_sync_catalog_security(self):
        """Lock native product.category ACLs to read-only and seed the catalog role once."""
        group = self.env.ref(self._CATALOG_GROUP_XMLID, raise_if_not_found=False)
        if not group:
            return

        acl_model = self.env['ir.model.access'].sudo()
        other_acls = acl_model.search([
            ('model_id.model', '=', 'product.category'),
            ('group_id', '!=', group.id),
            '|', '|',
            ('perm_write', '=', True),
            ('perm_create', '=', True),
            ('perm_unlink', '=', True),
        ])
        if other_acls:
            other_acls.write({
                'perm_write': False,
                'perm_create': False,
                'perm_unlink': False,
            })

        icp = self.env['ir.config_parameter'].sudo()
        if icp.get_param(self._CATALOG_ROLE_INIT_PARAM) == '1':
            return

        target_users = self.env['res.users'].sudo().search([
            ('login', 'in', list(self._CATALOG_ALLOWED_LOGINS)),
            ('active', '=', True),
        ])

        if 'user.role' in self.env:
            role_model = self.env['user.role'].sudo()
            company = self.env.company
            role = role_model.search([
                ('name', '=', self._CATALOG_ROLE_NAME),
                ('company_id', '=', company.id),
            ], limit=1)
            if not role:
                role = role_model.create({
                    'name': self._CATALOG_ROLE_NAME,
                    'company_id': company.id,
                    'group_ids': [(6, 0, [group.id])],
                    'user_ids': [(6, 0, target_users.ids)],
                })
            else:
                if group not in role.group_ids:
                    role.write({'group_ids': [(4, group.id)]})
                role.with_context(skip_role_check=True).write({
                    'user_ids': [(6, 0, target_users.ids)],
                })

        group.sudo().write({'users': [(6, 0, target_users.ids)]})
        icp.set_param(self._CATALOG_ROLE_INIT_PARAM, '1')
