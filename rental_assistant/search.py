import hashlib
import json
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db.models import Q
from django.forms import DecimalField

from listings.models import HouseListing


ROOMS = ("bedrooms", "dining_rooms", "balconies", "bathrooms")
PAGE_SIZE = 8
TYPES = dict(HouseListing.HOUSE_TYPES)
FILTERS = {
    'area': {'type': 'string', 'description': 'Area name or address fragment'},
    'types': {'type': 'array', 'items': {'type': 'string', 'enum': list(TYPES)}},
    'min_rent': {'type': 'number', 'description': 'Monthly lower bound in BDT'},
    'max_rent': {'type': 'number', 'description': 'Monthly upper bound in BDT'},
    'min_strict': {'type': 'boolean', 'description': 'Exclude the lower endpoint'},
    'max_strict': {'type': 'boolean', 'description': 'Exclude the upper endpoint'},
    **{field: {'type': 'integer', 'description': 'Minimum required count'} for field in ROOMS},
}


def validate_filters(args):
    if not isinstance(args, dict) or args.keys() - FILTERS.keys():
        raise ValueError('The assistant requested an unsupported search filter. Please rephrase.')
    criteria = {}
    for key, value in args.items():
        valid = True
        if key == 'area':
            valid = isinstance(value, str) and 0 < len(value.strip()) <= 100
            if valid:
                value = value.strip()
        elif key == 'types':
            valid = (isinstance(value, list) and 0 < len(value) <= len(TYPES)
                     and all(isinstance(t, str) and t in TYPES for t in value))
        elif key in ROOMS:
            valid = type(value) is int and 0 <= value <= 32767
        elif key.endswith('_strict'):
            valid = isinstance(value, bool)
        else:
            try:
                if type(value) not in (float, int):
                    raise ValidationError('Expected a number')
                value = str(DecimalField(min_value=0, max_digits=10, decimal_places=2).clean(value))
            except ValidationError:
                valid = False
        if not valid:
            raise ValueError('I could not use that search value. Please rephrase your requirements.')
        criteria[key] = value
    for bound in ('min', 'max'):
        if f'{bound}_rent' in criteria:
            criteria.setdefault(f'{bound}_strict', False)
        elif criteria.pop(f'{bound}_strict', False):
            raise ValueError('Please specify the rent amount for that limit.')
    if 'min_rent' in criteria and 'max_rent' in criteria:
        low, high = Decimal(criteria['min_rent']), Decimal(criteria['max_rent'])
        if low > high or (low == high and (criteria['min_strict'] or criteria['max_strict'])):
            raise ValueError('That rent range is empty. Please give a new minimum and maximum.')
    return criteria


def listing_facts(page):
    return {
        'total_matches': page.paginator.count,
        'listings': [
            {
                'title': home.title, 'area': home.area, 'monthly_rent_bdt': str(home.rent),
                'type': home.get_house_type_display(), 'description': home.description[:350],
                **{field: getattr(home, field) for field in ROOMS},
            }
            for home in page
        ],
    }


def fingerprint(facts):
    return hashlib.sha256(json.dumps(facts, sort_keys=True).encode()).hexdigest()


def search_listings(criteria):
    listings = HouseListing.objects.filter(status="available", is_reported=False)
    if area := criteria.get('area'):
        listings = listings.filter(Q(area__icontains=area) | Q(address__icontains=area))
    if types := criteria.get('types'):
        listings = listings.filter(house_type__in=types)
    for field in ROOMS:
        if field in criteria:
            listings = listings.filter(**{f'{field}__gte': criteria[field]})
    for key, operator in [('min', 'gt'), ('max', 'lt')]:
        if f'{key}_rent' in criteria:
            lookup = operator if criteria[f'{key}_strict'] else operator + 'e'
            listings = listings.filter(**{f'rent__{lookup}': criteria[f'{key}_rent']})
    return listings.order_by('rent', 'pk')


def describe(criteria):
    labels = dict(HouseListing.HOUSE_TYPES)
    parts = [labels[t] for t in criteria.get('types', [])]
    if 'area' in criteria:
        parts.append(criteria['area'].title())
    for key, inclusive, strict in [('min', 'at least', 'over'), ('max', 'up to', 'under')]:
        if f'{key}_rent' in criteria:
            word = strict if criteria[f'{key}_strict'] else inclusive
            parts.append(f"{word} ৳{criteria[f'{key}_rent']}/month")
    for field in ROOMS:
        if field in criteria:
            parts.append(f"{field.replace('_', ' ')} ≥ {criteria[field]}")
    return ' · '.join(parts) or 'All available homes'
