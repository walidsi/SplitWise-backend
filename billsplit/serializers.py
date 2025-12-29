from rest_framework import serializers
from decimal import Decimal
from .models import Bill, Participant, BillItem, ItemSplit


class ItemSplitSerializer(serializers.ModelSerializer):
    participant_name = serializers.CharField(source='participant.name', read_only=True)
    participant_color = serializers.CharField(source='participant.color', read_only=True)

    class Meta:
        model = ItemSplit
        fields = ['id', 'participant', 'participant_name', 'participant_color', 'share']


class BillItemSerializer(serializers.ModelSerializer):
    splits = ItemSplitSerializer(many=True, read_only=True)
    total_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = BillItem
        fields = ['id', 'name', 'price', 'quantity', 'total_price', 'splits', 'created_at']


class ParticipantSerializer(serializers.ModelSerializer):
    total_owed = serializers.SerializerMethodField()

    class Meta:
        model = Participant
        fields = ['id', 'name', 'color', 'total_owed', 'created_at']

    def get_total_owed(self, obj):
        """Calculate total amount owed by this participant"""
        bill = obj.bill
        
        # Calculate their share of items
        item_total = Decimal('0.00')
        for split in obj.item_splits.all():
            item_total += split.item.total_price * split.share

        # Calculate their proportion of the bill subtotal
        if bill.subtotal > 0:
            proportion = item_total / bill.subtotal
        else:
            # If no items assigned, split evenly
            participant_count = bill.participants.count()
            proportion = Decimal('1.00') / participant_count if participant_count > 0 else Decimal('0.00')

        # Add proportional tip and tax
        tip_share = bill.tip_amount * proportion
        tax_share = bill.tax_amount * proportion

        total = item_total + tip_share + tax_share
        return str(total.quantize(Decimal('0.01')))


class BillSerializer(serializers.ModelSerializer):
    participants = ParticipantSerializer(many=True, read_only=True)
    items = BillItemSerializer(many=True, read_only=True)
    tip_amount = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    total = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = Bill
        fields = [
            'id', 'name', 'subtotal', 'tip_type', 'tip_value', 
            'tip_amount', 'tax_amount', 'total', 'participants', 
            'items', 'created_at', 'updated_at'
        ]


class BillCreateSerializer(serializers.ModelSerializer):
    """Simplified serializer for creating bills"""
    class Meta:
        model = Bill
        fields = ['id', 'name', 'tip_type', 'tip_value', 'tax_amount']


class ItemSplitCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating/updating item splits"""
    class Meta:
        model = ItemSplit
        fields = ['id', 'item', 'participant', 'share']


class BulkItemSplitSerializer(serializers.Serializer):
    """Serializer for bulk updating item splits"""
    item_id = serializers.UUIDField()
    splits = serializers.ListField(
        child=serializers.DictField(
            child=serializers.CharField()
        )
    )

    def validate_splits(self, value):
        for split in value:
            if 'participant_id' not in split:
                raise serializers.ValidationError("Each split must have a participant_id")
            if 'share' not in split:
                raise serializers.ValidationError("Each split must have a share")
        return value


class CalculateSplitSerializer(serializers.Serializer):
    """Serializer for the split calculation endpoint"""
    bill_id = serializers.UUIDField()
