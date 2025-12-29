from django.contrib import admin
from .models import Bill, Participant, BillItem, ItemSplit


class ParticipantInline(admin.TabularInline):
    model = Participant
    extra = 1


class BillItemInline(admin.TabularInline):
    model = BillItem
    extra = 1


@admin.register(Bill)
class BillAdmin(admin.ModelAdmin):
    list_display = ['name', 'subtotal', 'tip_type', 'tip_value', 'total', 'created_at']
    list_filter = ['tip_type', 'created_at']
    search_fields = ['name']
    inlines = [ParticipantInline, BillItemInline]
    readonly_fields = ['tip_amount', 'total']


@admin.register(Participant)
class ParticipantAdmin(admin.ModelAdmin):
    list_display = ['name', 'bill', 'color', 'created_at']
    list_filter = ['bill']
    search_fields = ['name']


@admin.register(BillItem)
class BillItemAdmin(admin.ModelAdmin):
    list_display = ['name', 'bill', 'price', 'quantity', 'total_price']
    list_filter = ['bill']
    search_fields = ['name']


@admin.register(ItemSplit)
class ItemSplitAdmin(admin.ModelAdmin):
    list_display = ['item', 'participant', 'share']
    list_filter = ['item__bill']
