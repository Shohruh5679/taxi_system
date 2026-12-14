import 'dart:async';

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import 'booking_api.dart';
import 'booking_page.dart';
import 'driver_page.dart';
import 'phone_session.dart';

class PhoneSignIn extends StatefulWidget {
  const PhoneSignIn({super.key, required this.api, required this.useGps});

  final BookingApi api;
  final bool useGps;

  @override
  State<PhoneSignIn> createState() => _PhoneSignInState();
}

class _PhoneSignInState extends State<PhoneSignIn> {
  final _phone = TextEditingController();
  final _code = TextEditingController();
  late final PhoneSession _session = PhoneSession(widget.api);
  BookingApi? _booking;
  String? _challenge, _error;
  Timer? _resend;
  bool _working = false;
  bool _restoring = true;

  @override
  void initState() {
    super.initState();
    unawaited(_restore());
  }

  @override
  void dispose() {
    _resend?.cancel();
    _phone.dispose();
    _code.dispose();
    widget.api.close();
    super.dispose();
  }

  Future<void> _restore() async {
    await _run(() async {
      await _session.restore();
      if (mounted && _session.role != null) _openAccount();
    });
    if (mounted) setState(() => _restoring = false);
  }

  Future<void> _run(Future<void> Function() action) async {
    if (_working) return;
    setState(() {
      _working = true;
      _error = null;
    });
    try {
      await action();
    } on BookingError catch (error) {
      if (!mounted) return;
      final message = switch (error.code) {
        'otp_invalid' => 'Kod xato yoki muddati tugagan.',
        'phone_not_invited' => 'Bu raqam pilot ro‘yxatiga kiritilmagan.',
        'otp_cooldown' ||
        'auth_rate_limited' => 'Birozdan keyin qayta urinib ko‘ring.',
        'sms_unavailable' =>
          'SMS yuborib bo‘lmadi. Birozdan keyin urinib ko‘ring.',
        'session_invalid' => 'Sessiya tugadi. Qayta kiring.',
        'connection_insecure' => 'Kirish uchun HTTPS manzili kerak.',
        _ => 'Serverga ulanib bo‘lmadi. Qayta urinib ko‘ring.',
      };
      setState(() => _error = message);
      if (_booking != null) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(message)));
      }
    } finally {
      if (mounted) setState(() => _working = false);
    }
  }

  Future<void> _send() => _run(() async {
    final result = await widget.api.requestCode('+998${_phone.text}');
    if (!mounted) return;
    setState(() {
      _challenge = result['challenge_id'] as String;
      _code.clear();
    });
    _resend?.cancel();
    _resend = Timer(Duration(seconds: result['resend_in'] as int), () {
      if (mounted) setState(() => _resend = null);
    });
  });

  Future<void> _verify() => _run(() async {
    await _session.accept(await widget.api.verifyCode(_challenge!, _code.text));
    if (mounted) _openAccount();
  });

  void _openAccount() {
    _resend?.cancel();
    _resend = null;
    _challenge = null;
    _phone.clear();
    _code.clear();
    setState(() {
      _booking = BookingApi(
        widget.api.origin,
        '',
        accessToken: () async {
          try {
            return await _session.accessToken();
          } on BookingError catch (error) {
            if (error.code == 'session_invalid' && !_working) {
              unawaited(_clear());
            }
            rethrow;
          }
        },
        onSessionInvalid: () => unawaited(_clear()),
      );
    });
  }

  Future<void> _signOut() => _run(() async {
    try {
      await _session.logout();
    } on BookingError catch (error) {
      if (error.code != 'session_invalid') rethrow;
    }
    await _clear();
  });

  Future<void> _clear() async {
    if (mounted) setState(() => _booking = null);
    await _session.clear();
  }

  @override
  Widget build(BuildContext context) {
    if (_restoring) {
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }
    final booking = _booking;
    if (booking != null) {
      return _session.role == 'driver'
          ? DriverPage(
              api: booking,
              visible: true,
              useGps: widget.useGps,
              onSignOut: _signOut,
            )
          : BookingPage(api: booking, onSignOut: _signOut);
    }
    final verifying = _challenge != null;
    return Scaffold(
      appBar: AppBar(title: const Text('Xiva Taxi')),
      body: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 420),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text(
                  verifying
                      ? 'SMS kodini kiriting'
                      : 'Telefon raqami bilan kirish',
                  style: Theme.of(context).textTheme.headlineSmall,
                ),
                const SizedBox(height: 20),
                TextField(
                  key: ValueKey(verifying),
                  controller: verifying ? _code : _phone,
                  enabled: !_working,
                  keyboardType: TextInputType.number,
                  autofillHints: verifying
                      ? const [AutofillHints.oneTimeCode]
                      : const [AutofillHints.telephoneNumberNational],
                  inputFormatters: [FilteringTextInputFormatter.digitsOnly],
                  decoration: InputDecoration(
                    labelText: verifying ? 'Tasdiqlash kodi' : 'Telefon raqami',
                    prefixText: verifying ? null : '+998 ',
                  ),
                  maxLength: verifying ? 6 : 9,
                  onChanged: (_) => setState(() {}),
                ),
                if (_error case final error?)
                  Text(
                    error,
                    style: TextStyle(
                      color: Theme.of(context).colorScheme.error,
                    ),
                  ),
                const SizedBox(height: 12),
                FilledButton(
                  onPressed: _working
                      ? null
                      : verifying
                      ? (_code.text.length == 6 ? _verify : null)
                      : (_phone.text.length == 9 ? _send : null),
                  child: Text(verifying ? 'Kirish' : 'SMS kodini yuborish'),
                ),
                if (verifying) ...[
                  TextButton(
                    onPressed: _working || _resend != null ? null : _send,
                    child: const Text('Kodni qayta yuborish'),
                  ),
                  TextButton(
                    onPressed: _working
                        ? null
                        : () => setState(() {
                            _challenge = null;
                            _error = null;
                            _code.clear();
                          }),
                    child: const Text('Raqamni o‘zgartirish'),
                  ),
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }
}
