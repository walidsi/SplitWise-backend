from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from decimal import Decimal
from django.db import transaction
from .models import Bill, Participant, BillItem, ItemSplit
from .serializers import (
    BillSerializer, BillCreateSerializer,
    ParticipantSerializer, BillItemSerializer,
    ItemSplitSerializer, ItemSplitCreateSerializer
)


class BillViewSet(viewsets.ModelViewSet):
    """ViewSet for Bill CRUD operations"""
    queryset = Bill.objects.prefetch_related(
        'participants', 'items', 'items__splits', 'items__splits__participant'
    ).all()
    
    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return BillCreateSerializer
        return BillSerializer

    def perform_create(self, serializer):
        bill = serializer.save()
        # Recalculate subtotal from items (will be 0 initially)
        self.update_bill_subtotal(bill)

    @action(detail=True, methods=['post'])
    def recalculate(self, request, pk=None):
        """Recalculate bill subtotal from items"""
        bill = self.get_object()
        self.update_bill_subtotal(bill)
        serializer = BillSerializer(bill)
        return Response(serializer.data)

    @action(detail=True, methods=['get'])
    def summary(self, request, pk=None):
        """Get a summary of who owes what"""
        bill = self.get_object()
        participants = bill.participants.all()
        
        summary = []
        for participant in participants:
            item_total = Decimal('0.00')
            items_detail = []
            
            for split in participant.item_splits.select_related('item').all():
                amount = split.item.total_price * split.share
                item_total += amount
                items_detail.append({
                    'item_name': split.item.name,
                    'item_price': str(split.item.total_price),
                    'share': str(split.share),
                    'amount': str(amount.quantize(Decimal('0.01')))
                })

            # Calculate proportion for tip and tax
            if bill.subtotal > 0:
                proportion = item_total / bill.subtotal
            else:
                participant_count = participants.count()
                proportion = Decimal('1.00') / participant_count if participant_count > 0 else Decimal('0.00')

            tip_share = (bill.tip_amount * proportion).quantize(Decimal('0.01'))
            tax_share = (bill.tax_amount * proportion).quantize(Decimal('0.01'))
            total = item_total + tip_share + tax_share

            summary.append({
                'participant_id': str(participant.id),
                'participant_name': participant.name,
                'participant_color': participant.color,
                'items_total': str(item_total.quantize(Decimal('0.01'))),
                'tip_share': str(tip_share),
                'tax_share': str(tax_share),
                'total_owed': str(total.quantize(Decimal('0.01'))),
                'items': items_detail
            })

        return Response({
            'bill_name': bill.name,
            'bill_subtotal': str(bill.subtotal),
            'bill_tip': str(bill.tip_amount),
            'bill_tax': str(bill.tax_amount),
            'bill_total': str(bill.total),
            'participants': summary
        })

    def update_bill_subtotal(self, bill):
        """Update the bill subtotal based on items"""
        subtotal = sum(
            item.total_price for item in bill.items.all()
        )
        bill.subtotal = subtotal
        bill.save(update_fields=['subtotal'])


class ParticipantViewSet(viewsets.ModelViewSet):
    """ViewSet for Participant CRUD operations"""
    serializer_class = ParticipantSerializer

    def get_queryset(self):
        bill_id = self.kwargs.get('bill_pk')
        return Participant.objects.filter(bill_id=bill_id).prefetch_related(
            'item_splits', 'item_splits__item'
        )

    def perform_create(self, serializer):
        bill_id = self.kwargs.get('bill_pk')
        bill = Bill.objects.get(pk=bill_id)
        serializer.save(bill=bill)


class BillItemViewSet(viewsets.ModelViewSet):
    """ViewSet for BillItem CRUD operations"""
    serializer_class = BillItemSerializer

    def get_queryset(self):
        bill_id = self.kwargs.get('bill_pk')
        return BillItem.objects.filter(bill_id=bill_id).prefetch_related(
            'splits', 'splits__participant'
        )

    def perform_create(self, serializer):
        bill_id = self.kwargs.get('bill_pk')
        bill = Bill.objects.get(pk=bill_id)
        item = serializer.save(bill=bill)
        
        # Update bill subtotal
        self.update_bill_subtotal(bill)
        
        return item

    def perform_update(self, serializer):
        item = serializer.save()
        self.update_bill_subtotal(item.bill)

    def perform_destroy(self, instance):
        bill = instance.bill
        instance.delete()
        self.update_bill_subtotal(bill)

    def update_bill_subtotal(self, bill):
        """Update the bill subtotal based on items"""
        subtotal = sum(
            item.total_price for item in bill.items.all()
        )
        bill.subtotal = subtotal
        bill.save(update_fields=['subtotal'])

    @action(detail=True, methods=['post'])
    def split_equally(self, request, bill_pk=None, pk=None):
        """Split this item equally among all or specified participants"""
        item = self.get_object()
        participant_ids = request.data.get('participant_ids', [])
        
        with transaction.atomic():
            # Clear existing splits
            item.splits.all().delete()
            
            # Get participants
            if participant_ids:
                participants = Participant.objects.filter(
                    id__in=participant_ids, bill_id=bill_pk
                )
            else:
                participants = Participant.objects.filter(bill_id=bill_pk)
            
            if not participants:
                return Response(
                    {'error': 'No participants found'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Calculate equal share
            share = Decimal('1.00') / len(participants)
            
            # Create splits
            for participant in participants:
                ItemSplit.objects.create(
                    item=item,
                    participant=participant,
                    share=share
                )
        
        serializer = self.get_serializer(item)
        return Response(serializer.data)

    @action(detail=True, methods=['post'])
    def update_splits(self, request, bill_pk=None, pk=None):
        """Update splits for this item"""
        item = self.get_object()
        splits_data = request.data.get('splits', [])
        
        with transaction.atomic():
            # Clear existing splits
            item.splits.all().delete()
            
            # Create new splits
            for split_data in splits_data:
                participant_id = split_data.get('participant_id')
                share = Decimal(str(split_data.get('share', '1.0')))
                
                if participant_id:
                    ItemSplit.objects.create(
                        item=item,
                        participant_id=participant_id,
                        share=share
                    )
        
        serializer = self.get_serializer(item)
        return Response(serializer.data)


class ItemSplitViewSet(viewsets.ModelViewSet):
    """ViewSet for ItemSplit CRUD operations"""
    serializer_class = ItemSplitSerializer

    def get_queryset(self):
        item_id = self.kwargs.get('item_pk')
        return ItemSplit.objects.filter(item_id=item_id).select_related('participant')

    def perform_create(self, serializer):
        item_id = self.kwargs.get('item_pk')
        item = BillItem.objects.get(pk=item_id)
        serializer.save(item=item)
