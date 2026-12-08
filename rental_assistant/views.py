from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from accounts.models import UserProfile
from .llm import AssistantError, answer_question
from .search import PAGE_SIZE, describe, fingerprint, listing_facts, search_listings


@login_required
@require_http_methods(['GET', 'POST'])
def rental_assistant(request):
    if not UserProfile.objects.filter(user=request.user, user_type='renter').exists():
        raise PermissionDenied
    state = request.session.get('rental_search', {})
    error = draft = ''
    if request.method == 'POST':
        if 'reset' in request.POST:
            request.session.pop('rental_search', None)
            return redirect('rental_assistant')
        draft = request.POST.get('question', '').strip()
        try:
            if not 1 <= len(draft) <= 500:
                raise ValueError('Enter a question of up to 500 characters.')
            request.session['rental_search'] = answer_question(draft, state)
            return redirect('rental_assistant')
        except (AssistantError, ValueError) as exc:
            error = str(exc)
    context = {'draft': draft, 'error': error}
    if state:
        context.update(question=state['question'], reply=state.get('reply', ''),
                       earlier_messages=state.get('history', [])[:-2])
        if 'criteria' in state and not state.get('clarifying'):
            results = search_listings(state['criteria']).prefetch_related('images')
            page = Paginator(results, PAGE_SIZE).get_page(request.GET.get('page'))
            context.update(page=page, criteria=describe(state['criteria']))
            if state.get('snapshot') and (page.number != 1 or
                    fingerprint(listing_facts(page)) != state['snapshot']):
                context['reply'] = ''
    return render(request, 'assistant.html', context)
