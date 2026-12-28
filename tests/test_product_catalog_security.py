# -*- coding: utf-8 -*-

from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestProductCatalogSecurity(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.catalog_group = cls.env.ref('WB_data_product.group_product_catalog_creator')
        cls.base_user_group = cls.env.ref('base.group_user')

        manager_xmlids = (
            'product.group_product_manager',
            'sales_team.group_sale_manager',
            'purchase.group_purchase_manager',
            'stock.group_stock_manager',
            'mrp.group_mrp_manager',
        )
        normal_group_ids = [cls.base_user_group.id]
        for xmlid in manager_xmlids:
            grp = cls.env.ref(xmlid, raise_if_not_found=False)
            if grp:
                normal_group_ids.append(grp.id)

        cls.normal_user = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Normal Catalog Test User',
            'login': 'test_normal_catalog_user@wonderbrands.test',
            'email': 'test_normal_catalog_user@wonderbrands.test',
            'groups_id': [(6, 0, normal_group_ids)],
        })

        cls.authorized_user = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Authorized Catalog Test User',
            'login': 'test_auth_catalog_user@wonderbrands.test',
            'email': 'test_auth_catalog_user@wonderbrands.test',
            'groups_id': [(6, 0, [cls.base_user_group.id, cls.catalog_group.id])],
        })

        cls.seed_brand = cls.env['product.brand'].create({'name': 'Seed Brand Test'})
        cls.seed_cat = cls.env['internal.category'].create({'name': 'Seed Int Cat Test'})
        cls.seed_subcat = cls.env['internal.subcategory'].create({
            'name': 'Seed Int Subcat Test',
            'category_id': cls.seed_cat.id,
        })
        cls.seed_prod_cat = cls.env['product.category'].create({'name': 'Seed Prod Cat Test'})

    def _assert_crud_allowed(self, user, model_name, create_vals):
        model = self.env[model_name].with_user(user)
        for op in ('read', 'create', 'write', 'unlink'):
            self.assertTrue(model.has_access(op), f"{model_name} should allow {op} for authorized user")
        rec = model.create(create_vals)
        self.assertTrue(rec.exists())
        rec.read(['name'])
        rec.write({'name': f"{create_vals['name']} Edited"})
        self.assertEqual(rec.name, f"{create_vals['name']} Edited")
        rec.unlink()
        self.assertFalse(rec.exists())

    def _assert_read_only(self, user, model_name, seed_rec, create_vals):
        model = self.env[model_name].with_user(user)
        self.assertTrue(model.has_access('read'))
        for op in ('create', 'write', 'unlink'):
            self.assertFalse(model.has_access(op), f"{model_name} should block {op} for normal user")

        read_data = seed_rec.with_user(user).read(['name'])
        self.assertEqual(read_data[0]['name'], seed_rec.name)

        with self.assertRaises(AccessError):
            model.create(create_vals)
        with self.assertRaises(AccessError):
            seed_rec.with_user(user).write({'name': 'Unauthorized Edit'})
        with self.assertRaises(AccessError):
            seed_rec.with_user(user).unlink()

    def test_01_authorized_user_full_crud_on_all_four_models(self):
        self._assert_crud_allowed(self.authorized_user, 'product.brand', {'name': 'Auth Brand'})
        self._assert_crud_allowed(self.authorized_user, 'internal.category', {'name': 'Auth Int Cat'})
        self._assert_crud_allowed(
            self.authorized_user,
            'internal.subcategory',
            {'name': 'Auth Int Subcat', 'category_id': self.seed_cat.id},
        )
        self._assert_crud_allowed(self.authorized_user, 'product.category', {'name': 'Auth Prod Cat'})

    def test_02_normal_user_read_only_even_with_manager_groups(self):
        self._assert_read_only(self.normal_user, 'product.brand', self.seed_brand, {'name': 'Deny Brand'})
        self._assert_read_only(self.normal_user, 'internal.category', self.seed_cat, {'name': 'Deny Int Cat'})
        self._assert_read_only(
            self.normal_user,
            'internal.subcategory',
            self.seed_subcat,
            {'name': 'Deny Int Subcat', 'category_id': self.seed_cat.id},
        )
        self._assert_read_only(self.normal_user, 'product.category', self.seed_prod_cat, {'name': 'Deny Prod Cat'})

    def test_03_normal_user_can_select_existing_catalogs_on_product(self):
        tmpl = self.env['product.template'].with_user(self.normal_user).create({
            'name': 'Test Product Selection',
            'categ_id': self.seed_prod_cat.id,
            'internal_category': self.seed_cat.id,
            'sub_category_id': self.seed_subcat.id,
            'brand': self.seed_brand.id,
        })
        self.assertEqual(tmpl.categ_id, self.seed_prod_cat)
        self.assertEqual(tmpl.internal_category, self.seed_cat)
        self.assertEqual(tmpl.sub_category_id, self.seed_subcat)
        self.assertEqual(tmpl.brand, self.seed_brand)

    def test_04_product_category_python_guard_survives_acl_reset_and_allows_sudo(self):
        # Even if a core module upgrade re-opens product.category ACLs, Python guard blocks non-group users
        core_acl = self.env.ref('product.access_product_category_manager')
        core_acl.sudo().write({'perm_write': True, 'perm_create': True, 'perm_unlink': True})

        with self.assertRaises(AccessError):
            self.env['product.category'].with_user(self.normal_user).create({'name': 'Bypass Try'})
        with self.assertRaises(AccessError):
            self.seed_prod_cat.with_user(self.normal_user).write({'name': 'Bypass Edit'})
        with self.assertRaises(AccessError):
            self.seed_prod_cat.with_user(self.normal_user).unlink()

        # Internal sudo() processes remain allowed
        sudo_cat = self.env['product.category'].sudo().create({'name': 'Sudo Cat'})
        sudo_cat.sudo().write({'name': 'Sudo Cat Edited'})
        sudo_cat.sudo().unlink()
