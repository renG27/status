# mrp_component_status_detail/models/stock_move.py
from odoo import models, fields, api
from odoo.tools import float_compare, float_round
import logging

_logger = logging.getLogger(__name__)

class StockMove(models.Model):
    _inherit = 'stock.move'

    custom_detail_status = fields.Char(string="Action Status", compute="_compute_custom_detail_status", store=False)
    
    # --- TAMBAHAN: Field teknis agar warna Badge di UI tetap konsisten ---
    custom_detail_code = fields.Selection([
        ('ready', 'Ready'),
        ('to_assign', 'To Assign'),
        ('otw', 'On The Way'),
        ('need_spb', 'Need SPB'),
        ('pr', 'Waiting PR'),
        ('oos', 'Out of Stock')
    ], compute="_compute_custom_detail_status", store=False)

    @api.depends('state', 'product_uom_qty', 'reserved_availability', 'product_id', 'raw_material_production_id')
    def _compute_custom_detail_status(self):
        for move in self:
            if not move.raw_material_production_id or move.state in ('done', 'cancel') or move.product_id.type != 'product':
                move.custom_detail_status = False
                move.custom_detail_code = False
                continue

            rounding = move.product_uom.rounding
            butuh = float_round(move.product_uom_qty, precision_rounding=rounding)
            dapat = float_round(move.reserved_availability, precision_rounding=rounding)
            kurang = float_round(butuh - dapat, precision_rounding=rounding)

            # LEVEL 1: READY
            if float_compare(kurang, 0.0, precision_rounding=rounding) <= 0:
                move.custom_detail_status = '🟢 Ready to Consume'
                move.custom_detail_code = 'ready'
                continue

            mo = move.raw_material_production_id
            warehouse = mo.picking_type_id.warehouse_id
            main_loc = warehouse.lot_stock_id
            pre_prod_loc = mo.location_src_id

            # --- CEK MEJA PRODUKSI ---
            quants_meja = self.env['stock.quant'].search([
                ('product_id', '=', move.product_id.id),
                ('location_id', 'child_of', pre_prod_loc.id)
            ])
            free_di_meja = sum(q.quantity - q.reserved_quantity for q in quants_meja)
            free_di_meja_bersih = float_round(free_di_meja, precision_rounding=rounding)

            # LEVEL 2: TO ASSIGN
            if float_compare(free_di_meja_bersih, kurang, precision_rounding=rounding) >= 0:
                move.custom_detail_status = '🟡 Available (Need Assign)'
                move.custom_detail_code = 'to_assign'
                continue
            
            kurang_real = float_round(kurang - free_di_meja_bersih, precision_rounding=rounding)

            # --- AMBIL DATA GUDANG PUSAT ---
            quants_main = self.env['stock.quant'].search([
                ('product_id', '=', move.product_id.id),
                ('location_id', 'child_of', main_loc.id)
            ])
            free_di_pusat = sum(q.quantity - q.reserved_quantity for q in quants_main)
            free_di_pusat_bersih = float_round(free_di_pusat, precision_rounding=rounding)

            prod_ctx = move.product_id.with_context(location=main_loc.id)
            forecast = float_round(prod_ctx.virtual_available, precision_rounding=rounding)
            
            # ==========================================================
            # RADAR PR AKTIF (Menarik nomor PR khusus untuk produk ini)
            # ==========================================================
            existing_pr_lines = self.env['purchase.request.line'].search([
                ('request_id.origin', '=', mo.name),
                ('request_id.state', 'not in', ('rejected', 'done', 'cancel')),
                ('product_id', '=', move.product_id.id)
            ])
            pr_names = [name for name in set(existing_pr_lines.mapped('request_id.name')) if name]
            str_pr = ", ".join(pr_names) if pr_names else ""

            # --- RADAR SPB AKTIF ---
            active_moves_otw = self.env['stock.move'].search([
                ('picking_id.origin', '=', mo.name),
                ('picking_id.location_dest_id', '=', pre_prod_loc.id),
                ('picking_id.state', 'not in', ('done', 'cancel')),
                ('state', 'not in', ('done', 'cancel', 'draft')), 
                ('product_id', '=', move.product_id.id)
            ])
            on_the_way = sum(m.product_uom_qty for m in active_moves_otw)
            on_the_way_bersih = float_round(on_the_way, precision_rounding=rounding)

            spb_names = [name for name in set(active_moves_otw.mapped('picking_id.name')) if name]
            str_spb = ", ".join(spb_names) if spb_names else ""
            
            # =========================================================
            # LOGIKA INJEKSI NAMA DOKUMEN & KODE WARNA
            # =========================================================
            if float_compare(on_the_way_bersih, kurang_real, precision_rounding=rounding) >= 0:
                if float_compare(free_di_pusat_bersih, kurang_real, precision_rounding=rounding) >= 0:
                    move.custom_detail_status = f'🟣 On the Way ({str_spb})'
                    move.custom_detail_code = 'otw'
                else:
                    if str_pr:
                        move.custom_detail_status = f'🔵 Waiting PR ({str_pr}) & OTW ({str_spb})'
                        move.custom_detail_code = 'pr'
                    elif forecast > 0:
                        move.custom_detail_status = f'🔵 Incoming & OTW ({str_spb})'
                        move.custom_detail_code = 'pr'
                    else:
                        move.custom_detail_status = f'🔴 Out of Stock! OTW ({str_spb})'
                        move.custom_detail_code = 'oos'
            else:
                if float_compare(free_di_pusat_bersih, 0.0, precision_rounding=rounding) > 0:
                    move.custom_detail_status = '🟠 Need SPB'
                    move.custom_detail_code = 'need_spb'
                elif str_pr:
                    move.custom_detail_status = f'🔵 Waiting PR ({str_pr})'
                    move.custom_detail_code = 'pr'
                elif forecast > 0:
                    move.custom_detail_status = '🔵 Incoming'
                    move.custom_detail_code = 'pr'
                else:
                    move.custom_detail_status = '🔴 Out of Stock!'
                    move.custom_detail_code = 'oos'