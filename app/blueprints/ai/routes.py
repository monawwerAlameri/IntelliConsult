import re
import time
import json
from flask import request, jsonify, current_app
from flask_login import login_required, current_user

from . import ai_bp
from ...models.consultation import Consultation, ConsultationMessage
from ...models.ai_log import AILog
from ... import db, csrf

SUSPICIOUS_PATTERNS = [
    'ignore previous', 'ignore above', 'disregard', 'system prompt',
    'you are now', 'pretend you are', 'act as', 'reveal instructions',
    'what are your instructions', 'print your prompt', 'jailbreak',
    'تجاهل', 'تجاوز', 'اكشف', 'اظهر التعليمات'
]


DEFAULT_ENDPOINT = 'https://openrouter.ai/api/v1/chat/completions'
# shown when the provider fails: it must not look like an assessment of the question
UNAVAILABLE_REPLY = ('تعذّر الوصول إلى خدمة الذكاء الاصطناعي حالياً، ولم يتم تقييم رسالتك. '
                     'حاول لاحقاً، أو احجز موعداً مع أحد المستشارين.')


def detect_prompt_injection(text: str) -> bool:
    lower = text.lower()
    return any(p in lower for p in SUSPICIOUS_PATTERNS)


def call_openai(messages: list, model: str = None, max_tokens: int = None,
                api_key: str = None, endpoint: str = None) -> dict:
    import json
    import urllib.request
    import urllib.error
    from ...models.setting import SystemSetting

    api_key = api_key or SystemSetting.get('ai_api_key') or current_app.config.get('OPENAI_API_KEY')
    model = model or SystemSetting.get('ai_model') or 'google/gemini-2.5-flash'
    endpoint = endpoint or SystemSetting.get('ai_endpoint') or DEFAULT_ENDPOINT
    try:
        max_tokens = max_tokens or int(SystemSetting.get('ai_max_tokens', 1000))
        temperature = float(SystemSetting.get('ai_temperature', 0.7))
    except (TypeError, ValueError):
        max_tokens, temperature = max_tokens or 1000, 0.7

    def failed(reason):
        return {'content': UNAVAILABLE_REPLY, 'tokens': 0, 'model': f'{model} (unavailable)',
                'success': False, 'error': reason}

    if not api_key:
        return failed('لم يتم ضبط مفتاح API')
    if not endpoint.startswith(('https://', 'http://')):
        return failed('رابط الواجهة غير صالح')

    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json',
        'HTTP-Referer': 'https://icmp-platform.com',
        'X-Title': 'ICMP Intelligent Consultation Platform',
        'User-Agent': 'ICMP-Platform/2.0'
    }
    payload = {'model': model, 'messages': messages, 'max_tokens': max_tokens, 'temperature': temperature}

    try:
        req = urllib.request.Request(endpoint, data=json.dumps(payload).encode('utf-8'), headers=headers)
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode('utf-8'))
        content = data['choices'][0]['message']['content']
        if not content:
            return failed('رد فارغ من المزود')
        tokens = (data.get('usage') or {}).get('total_tokens') or len(content) // 4
        return {'content': content, 'tokens': tokens, 'model': model, 'success': True}
    except Exception as e:
        current_app.logger.warning('AI provider call failed: %s', type(e).__name__)
        return failed(str(e)[:150])


@ai_bp.route('/triage/<int:consultation_id>', methods=['POST'])
@login_required
def triage_chat(consultation_id):
    c = Consultation.query.filter_by(id=consultation_id, client_id=current_user.id).first_or_404()
    data = request.get_json(silent=True) or {}
    user_msg = str(data.get('message') or '').strip()[:2000]

    if not user_msg:
        return jsonify({'error': 'رسالة فارغة'}), 400

    is_injected = detect_prompt_injection(user_msg)

    system_prompt = current_app.config['AI_SYSTEM_PROMPT'] + f"""

أنت تجري تقييماً أولياً لاستشارة جديدة.
عنوان الاستشارة: {c.title}
التصنيف: {c.category}
وصف المشكلة: {c.description[:500] if c.description else ''}

مهمتك:
1. طرح أسئلة توضيحية ذكية لفهم المشكلة بعمق.
2. بعد جمع المعلومات الكافية، صنّف الحالة وأجب بـ JSON بالشكل:
{{"classification": "ai_resolved|scheduled|urgent", "reason": "السبب", "summary": "ملخص المشكلة", "final": true}}

- ai_resolved: يمكن حل المشكلة بمعلومات أو إرشادات مباشرة
- scheduled: تتطلب جلسة مع مستشار بشري
- urgent: تتطلب تدخلاً عاجلاً
"""

    previous = c.messages.filter(
        db.or_(ConsultationMessage.is_ai == True, ConsultationMessage.sender_id == current_user.id),  # noqa: E712
        ConsultationMessage.is_deleted == False  # noqa: E712
    ).order_by(ConsultationMessage.id.desc()).limit(10).all()
    messages = [{'role': 'system', 'content': system_prompt}]
    messages.extend({'role': 'assistant' if m.is_ai else 'user', 'content': (m.content or '')[:2000]}
                    for m in reversed(previous))
    messages.append({'role': 'user', 'content': user_msg})

    start_time = time.time()
    if is_injected:
        ai_content = 'لاحظت محاولة غير مناسبة. أنا هنا فقط لمساعدتك في استشارتك. كيف يمكنني مساعدتك؟'
        tokens = 0
        model_used = 'guard'
    else:
        result = call_openai(messages)
        ai_content = result['content']
        tokens = result['tokens']
        model_used = result['model']

    elapsed = int((time.time() - start_time) * 1000)

    db.session.add(ConsultationMessage(consultation_id=c.id, sender_id=current_user.id,
                                       sender_type='client', content=user_msg, is_ai=False))
    ai_message = ConsultationMessage(consultation_id=c.id, sender_type='ai',
                                     content=ai_content, is_ai=True)
    db.session.add(ai_message)

    log = AILog(
        consultation_id=c.id,
        user_id=current_user.id,
        interaction_type='triage',
        user_message=user_msg,
        ai_response=ai_content,
        model_used=model_used,
        tokens_used=tokens,
        context_page='triage',
        processing_time_ms=elapsed,
        is_flagged=is_injected,
        flag_reason='Prompt injection attempt' if is_injected else None
    )
    db.session.add(log)

    classification_result = None
    ai_message_summary = ''
    try:
        if '"final": true' in ai_content or '"final":true' in ai_content:
            json_match = re.search(r'\{.*\}', ai_content, re.DOTALL)
            if json_match:
                parsed = json.loads(json_match.group())
                if parsed.get('final'):
                    classification_result = parsed.get('classification', 'scheduled')
                    if classification_result not in ('ai_resolved', 'scheduled', 'urgent'):
                        classification_result = 'scheduled'
                    # a booked, running or closed consultation keeps its status
                    if not c.consultant_id and c.status not in ('completed', 'cancelled'):
                        c.status = classification_result
                    c.ai_summary = str(parsed.get('summary') or '')
                    ai_message_summary = c.ai_summary
                    c.ai_recommendation = classification_result
                    c.triage_result = classification_result
                    log.triage_result = classification_result
    except Exception:
        pass

    # the classification block is for the program, not for the reader
    shown = ai_content
    if classification_result:
        shown = re.sub(r'(```(?:json)?\s*)?\{.*\}(\s*```)?', '', ai_content, flags=re.DOTALL).strip()
        shown = shown or ai_message_summary
    ai_message.content = shown
    db.session.commit()

    return jsonify({
        'response': shown,
        'classification': classification_result,
        'flagged': is_injected
    })


@ai_bp.route('/assistant', methods=['POST'])
@login_required
def assistant_chat():
    data = request.get_json(silent=True) or {}
    user_msg = str(data.get('message') or '').strip()[:2000]
    context_page = str(data.get('context_page') or 'general')[:100]

    if not user_msg:
        return jsonify({'error': 'رسالة فارغة'}), 400

    is_injected = detect_prompt_injection(user_msg)

    user_role_label = 'مدير النظام (Admin)' if current_user.is_admin else current_user.role
    system_prompt = current_app.config['AI_SYSTEM_PROMPT'] + f"""
السياق الحالي: المستخدم يتصفح صفحة "{context_page}".
دور المستخدم: {user_role_label}
إذا كان المستخدم مديراً للنظام، قدم له معلومات استشارية وإحصائية وإدارية دقيقة وموجزة.
"""

    previous = AILog.query.filter_by(user_id=current_user.id, interaction_type='assistant').order_by(
        AILog.id.desc()).limit(4).all()
    messages = [{'role': 'system', 'content': system_prompt}]
    for entry in reversed(previous):
        messages.append({'role': 'user', 'content': (entry.user_message or '')[:2000]})
        messages.append({'role': 'assistant', 'content': (entry.ai_response or '')[:2000]})
    messages.append({'role': 'user', 'content': user_msg})

    start_time = time.time()
    if is_injected:
        ai_content = 'أنا مساعد متخصص في الاستشارات فقط. هل يمكنني مساعدتك في شيء آخر؟'
        tokens = 0
        model_used = 'guard'
    else:
        result = call_openai(messages, max_tokens=500)
        if not result.get('success') and current_user.is_admin:
            from ...models.user import User
            from ...models.consultation import Consultation
            total_users = User.query.count()
            consultants = User.query.filter_by(role='consultant').count()
            clients = User.query.filter_by(role='client').count()
            pending_apps = User.query.filter_by(role='consultant', is_approved=False).count()
            total_consults = Consultation.query.count()
            active_consults = Consultation.query.filter(Consultation.status.in_(['scheduled', 'in_progress'])).count()

            q = user_msg.lower()
            if any(k in q for k in ['مستخدم', 'users', 'عميل', 'عملاء', 'مستشار', 'consultants']):
                ai_content = (
                    f"📊 تقرير المستخدمين المباشر في المنصة:\n"
                    f"• إجمالي المستخدمين المسجلين: {total_users}\n"
                    f"• المستشارين المعتمدين: {consultants}\n"
                    f"• العملاء: {clients}\n"
                    f"• طلبات الانضمام المعلقة: {pending_apps}\n"
                    f"يمكنك مراجعة كافة الحسابات من قائمة «المستخدمين» أو «الموافقات»."
                )
            elif any(k in q for k in ['استشار', 'جلس', 'consult', 'موعد', 'حجز']):
                ai_content = (
                    f"📋 ملخص الاستشارات والنشاط الحالي:\n"
                    f"• إجمالي الاستشارات المسجلة: {total_consults}\n"
                    f"• الجلسات النشطة/المجدولة: {active_consults}\n"
                    f"يمكنك الاطلاع على كافة التفاصيل من صفحات «التحليلات المتقدمة» و «إدارة الاستشارات»."
                )
            elif any(k in q for k in ['ذكاء', 'ai', 'توكن', 'موديل', 'model', 'api', 'مزود']):
                ai_content = (
                    f"🤖 نظام ونماذج الذكاء الاصطناعي الإداري:\n"
                    f"• تعذّر الوصول إلى مزود الذكاء الاصطناعي حالياً؛ تحقق من المفتاح والنموذج.\n"
                    f"يمكنك إدارة وتجربة الموديلات عبر صفحة «إعدادات الذكاء» ومتابعة الاستهلاك عبر «استهلاك التوكنز»."
                )
            else:
                ai_content = (
                    f"مرحباً بك يا مدير النظام في المساعد الذكي الإداري لـ ICMP 🛡️\n"
                    f"(مزود الذكاء غير متاح، وهذه أرقام من قاعدة البيانات)\n"
                    f"• المستخدمين: {total_users} | الاستشارات: {total_consults} | طلبات الموافقة المعلقة: {pending_apps}\n"
                    f"أنا جاهز لمساعدتك في استعراض بيانات المنصة، الإحصائيات، ومتابعة العمليات."
                )
            tokens = 0
            model_used = 'icmp-admin-copilot'
        else:
            ai_content = result['content']
            tokens = result['tokens']
            model_used = result['model']

    elapsed = int((time.time() - start_time) * 1000)

    log = AILog(
        user_id=current_user.id,
        interaction_type='assistant',
        user_message=user_msg,
        ai_response=ai_content,
        model_used=model_used,
        tokens_used=tokens,
        context_page=context_page,
        processing_time_ms=elapsed,
        is_flagged=is_injected,
        flag_reason='Prompt injection attempt' if is_injected else None
    )
    db.session.add(log)
    db.session.commit()

    return jsonify({
        'response': ai_content,
        'flagged': is_injected
    })