from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from accounts.models import UserProfile
from .llm import AssistantError, answer_question
from .search import PAGE_SIZE, describe, fingerprint, listing_facts, search_listings


def chat_context(state, page_number):
    if not state:
        return {}

    context = {
        'question': state['question'],
        'reply': state.get('reply', ''),
        'earlier_messages': state.get('history', [])[:-2],
    }
    if state.get('clarifying') or 'criteria' not in state:
        return context

    criteria = state['criteria']
    listings = search_listings(criteria).prefetch_related('images')
    page = Paginator(listings, PAGE_SIZE).get_page(page_number)
    context['page'] = page
    context['criteria'] = describe(criteria)

    saved_snapshot = state.get('snapshot')
    if saved_snapshot:
        if page.number != 1 or fingerprint(listing_facts(page)) != saved_snapshot:
            context['reply'] = ''
    return context


@login_required
@require_http_methods(['GET', 'POST'])
def rental_assistant(request):
    is_renter = UserProfile.objects.filter(user=request.user, user_type='renter').exists()
    if not is_renter:
        raise PermissionDenied

    state = request.session.get('rental_search', {})
    draft = ''
    error = ''
    if request.method == 'POST':
        if 'reset' in request.POST:
            request.session.pop('rental_search', None)
            return redirect('rental_assistant')

        draft = request.POST.get('question', '').strip()
        if not draft or len(draft) > 500:
            error = 'Enter a question of up to 500 characters.'
        else:
            try:
                request.session['rental_search'] = answer_question(draft, state)
            except (AssistantError, ValueError) as exc:
                error = str(exc)
            else:
                return redirect('rental_assistant')

    context = chat_context(state, request.GET.get('page'))
    context['draft'] = draft
    context['error'] = error
    return render(request, 'rental_assistant/assistant.html', context)
