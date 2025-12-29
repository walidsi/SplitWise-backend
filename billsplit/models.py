from django.db import models
import uuid
from decimal import Decimal


class Bill(models.Model):
    """Main bill model that holds the overall bill information"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255, default="New Bill")
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    tip_type = models.CharField(
        max_length=10,
        choices=[('percentage', 'Percentage'), ('fixed', 'Fixed Amount')],
        default='percentage'
    )
    tip_value = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    tax_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def tip_amount(self):
        """Calculate the tip amount based on type"""
        if self.tip_type == 'percentage':
            return (self.subtotal * self.tip_value / 100).quantize(Decimal('0.01'))
        return self.tip_value

    @property
    def total(self):
        """Calculate total including tip and tax"""
        return self.subtotal + self.tip_amount + self.tax_amount

    def __str__(self):
        return f"{self.name} - ${self.total}"

    class Meta:
        ordering = ['-created_at']


class Participant(models.Model):
    """People who are splitting the bill"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    bill = models.ForeignKey(Bill, on_delete=models.CASCADE, related_name='participants')
    name = models.CharField(max_length=255)
    color = models.CharField(max_length=7, default='#6366f1')  # Hex color for UI
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

    class Meta:
        ordering = ['created_at']


class BillItem(models.Model):
    """Individual items on the bill"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    bill = models.ForeignKey(Bill, on_delete=models.CASCADE, related_name='items')
    name = models.CharField(max_length=255)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def total_price(self):
        return self.price * self.quantity

    def __str__(self):
        return f"{self.name} - ${self.price}"

    class Meta:
        ordering = ['created_at']


class ItemSplit(models.Model):
    """Maps items to participants with their share"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    item = models.ForeignKey(BillItem, on_delete=models.CASCADE, related_name='splits')
    participant = models.ForeignKey(Participant, on_delete=models.CASCADE, related_name='item_splits')
    share = models.DecimalField(
        max_digits=5, 
        decimal_places=2, 
        default=Decimal('1.00'),
        help_text="Share of the item (1.0 = 100%, 0.5 = 50%)"
    )

    class Meta:
        unique_together = ['item', 'participant']

    def __str__(self):
        return f"{self.participant.name} - {self.item.name} ({self.share * 100}%)"
