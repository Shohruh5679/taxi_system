import 'dart:async';
import 'dart:math' as math;

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';
import 'package:uuid/uuid.dart';

import 'booking_api.dart';
import 'cash_payment.dart';
import 'driver_earnings.dart';
import 'driver_gps.dart';
import 'ride_history.dart';

class DriverPage extends StatefulWidget {
  const DriverPage({
    super.key,
    required this.api,
    required this.visible,
    required this.useGps,
    this.gps = const DriverGps(),
    this.onSignOut,
  });
  final BookingApi api;
  final bool visible;
  final bool useGps;
  final DriverGps gps;
  final VoidCallback? onSignOut;

  @override
  State<DriverPage> createState() => _DriverPageState();
}

class _DriverPageState extends State<DriverPage> {
  final _uuid = const Uuid();
  final _actionKeys = <String, String>{};
  final _pin = TextEditingController();
  Timer? _timer;
  Json? _availability, _offer, _ride, _completed;
  String? _error;
  bool _loading = false;
  bool _working = false;
  int _tick = 0;
  int _generation = 0;
  int _sequence = 0;
  String? _epoch, _gpsError;
  DateTime? _lastSampleAt;
  bool _gpsInFlight = false;

  bool get _visible =>
      widget.visible &&
      (WidgetsBinding.instance.lifecycleState == null ||
          WidgetsBinding.instance.lifecycleState == AppLifecycleState.resumed);

  @override
  void initState() {
    super.initState();
    _timer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (!_visible) return;
      if (_offer != null) setState(() {});
      if (++_tick % 2 == 0) unawaited(_refresh());
      if (_tick % 5 == 0) unawaited(_sendLocation());
    });
  }

  @override
  void didUpdateWidget(covariant DriverPage oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.visible && !oldWidget.visible) unawaited(_refresh());
  }

  @override
  void dispose() {
    _timer?.cancel();
    _pin.dispose();
    widget.api.close();
    super.dispose();
  }

  Future<void> _refresh() async {
    if (_working || _loading) return;
    _loading = true;
    final generation = _generation;
    try {
      final availability = await widget.api.availability();
      final state = availability['state'];
      final ride = state == 'busy' ? await widget.api.activeRide() : null;
      final offer = state == 'online' ? await widget.api.pendingOffer() : null;
      if (!mounted || _working || generation != _generation) return;
      setState(() {
        if (_availability?['version'] != availability['version'] ||
            _offer?['id'] != offer?['id']) {
          _actionKeys.clear();
        }
        _availability = availability;
        _syncTracking(availability);
        _offer = offer;
        if (_ride?['id'] != ride?['id']) {
          _pin.clear();
          _actionKeys.clear();
        }
        _ride = ride;
        if (_error == 'Server bilan aloqa uzildi.') _error = null;
      });
    } on BookingError catch (error) {
      if (mounted && !_working && generation == _generation) {
        setState(() => _error = _message(error));
      }
    } finally {
      _loading = false;
    }
  }

  void _syncTracking(Json availability) {
    final epoch = availability['tracking_epoch'] as String?;
    final last = availability['last_seq'] as int? ?? 0;
    if (epoch != _epoch) {
      _epoch = epoch;
      _sequence = last;
      _lastSampleAt = null;
      _gpsError = null;
    } else {
      _sequence = math.max(_sequence, last);
    }
  }

  Future<void> _sendLocation() async {
    final epoch = _epoch;
    if (!widget.useGps ||
        !_visible ||
        _working ||
        _gpsInFlight ||
        epoch == null) {
      return;
    }
    _gpsInFlight = true;
    try {
      final fix = await widget.gps.sample(askPermission: false);
      if (!mounted || !_visible || _working || _epoch != epoch) return;
      final sampledAt = DateTime.parse(fix['recorded_at'] as String);
      if (_lastSampleAt != null && !sampledAt.isAfter(_lastSampleAt!)) return;
      await widget.api.sendPosition(epoch, ++_sequence, fix);
      if (mounted && _epoch == epoch) {
        _lastSampleAt = sampledAt;
        if (_gpsError != null) setState(() => _gpsError = null);
      }
    } on BookingError catch (error) {
      if (mounted &&
          _epoch == epoch &&
          !['gps_sample_old', 'gps_rate_limited'].contains(error.code)) {
        setState(() => _gpsError = _message(error));
      }
    } finally {
      _gpsInFlight = false;
    }
  }

  String _message(BookingError error) => switch (error.code) {
    'missing_token' ||
    'authentication_required' ||
    'driver_required' => 'Haydovchi sessiyasi yaroqsiz. Qayta kiring.',
    'network_unavailable' => 'Server bilan aloqa uzildi.',
    'offer_unavailable' ||
    'offer_not_found' => 'Taklif muddati tugadi yoki bekor qilindi.',
    'driver_busy' => 'Sizda faol buyurtma bor.',
    'availability_changed' => 'Holat o‘zgardi. Qayta urinib ko‘ring.',
    'ride_changed' => 'Safar holati o‘zgardi. Qayta urinib ko‘ring.',
    'pickup_pin_incorrect' =>
      'PIN noto‘g‘ri. ${error.remainingAttempts ?? 0} ta urinish qoldi.',
    'pickup_pin_locked' =>
      'PIN bloklandi. Yo‘lovchi bu buyurtmani bekor qilishi mumkin.',
    'gps_permission_required' =>
      'Onlayn bo‘lish uchun joylashuvga ruxsat bering.',
    'gps_permission_permanent' =>
      'Android sozlamalarida joylashuv ruxsatini yoqing.',
    'gps_service_disabled' => 'Qurilmada joylashuv xizmatini yoqing.',
    'gps_timeout' ||
    'gps_location_required' ||
    'gps_inaccurate' ||
    'gps_location_stale' =>
      'Yangilangan aniq GPS signali kerak. Ochiq joyda qayta urinib ko‘ring.',
    'gps_too_far' => 'Avval tegishli bekatga yaqinlashing.',
    'gps_outside_area' => 'Joylashuvingiz Xiva sinov hududidan tashqarida.',
    'gps_sample_time' => 'Qurilma vaqti yoki joylashuv namunasi eskirgan.',
    'gps_session_changed' => 'GPS sessiyasi o‘zgardi. Holat yangilanmoqda.',
    'gps_unavailable' => 'Qurilmada joylashuvni aniqlab bo‘lmadi.',
    _ => 'So‘rov bajarilmadi. Qayta urinib ko‘ring.',
  };

  Future<void> _command(Future<void> Function() action) async {
    if (_working) return;
    _generation += 1;
    setState(() {
      _working = true;
      _error = null;
    });
    try {
      await action();
    } on BookingError catch (error) {
      if (mounted) setState(() => _error = _message(error));
    } finally {
      if (mounted) {
        setState(() => _working = false);
        unawaited(_refresh());
      }
    }
  }

  Future<void> _toggle(String state) => _command(() async {
    final version = _availability!['version'] as int;
    final initialLocation = state == 'online' && widget.useGps
        ? await widget.gps.sample(askPermission: true)
        : null;
    if (!mounted || !_visible) return;
    final key = initialLocation != null
        ? _uuid.v4()
        : _actionKeys.putIfAbsent('availability:$state:$version', _uuid.v4);
    final result = await widget.api.setAvailability(
      state,
      version,
      key,
      initialLocation: initialLocation,
    );
    if (!mounted) return;
    setState(() {
      _availability = result;
      _syncTracking(result);
      if (state == 'offline') _offer = null;
    });
  });

  Future<void> _respond(Json offer, bool accept) => _command(() async {
    final key = _actionKeys.putIfAbsent('${offer['id']}:$accept', _uuid.v4);
    final result = await widget.api.respondToOffer(
      offer,
      accept: accept,
      key: key,
    );
    if (!mounted) return;
    setState(() {
      _offer = null;
      if (accept) {
        _completed = null;
        _ride = result;
        _availability = {..._availability!, 'state': 'busy'};
      }
    });
  });

  String _rideKey(Json ride, String action) =>
      "ride:${ride['id']}:${ride['version']}:$action";

  Future<void> _advance(Json ride, String action) => _command(() async {
    final key = _actionKeys.putIfAbsent(_rideKey(ride, action), _uuid.v4);
    final result = await widget.api.driverRideAction(
      ride,
      action,
      key,
      pin: action == 'start' ? _pin.text : null,
    );
    if (!mounted) return;
    setState(() {
      _pin.clear();
      if (result['status'] == 'completed') {
        _completed = result;
        _ride = null;
        _availability = {..._availability!, 'state': 'online'};
      } else {
        _ride = result;
      }
    });
  });

  int _remainingSeconds(Json offer) {
    final remaining = DateTime.parse(offer['expires_at'] as String)
        .difference(DateTime.now());
    return (remaining.inMilliseconds / 1000).ceil().clamp(0, 120);
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final offer = _offer;
    final ride = _ride;
    final completed = _completed;
    final state = _availability?['state'];
    final status = switch (state) {
      'busy' => 'Faol buyurtma bor',
      'online' => 'Onlayn · takliflar qabul qilinadi',
      'offline' => 'Oflayn · takliflar kelmaydi',
      _ => 'Holat yuklanmoqda…',
    };
    final seconds = offer == null ? 0 : _remainingSeconds(offer);
    final allowed = (ride?['allowed_actions'] as List?)?.cast<String>() ?? [];
    final rideAction = allowed.firstOrNull;
    final actionLabel = switch (rideAction) {
      'arriving' => 'Yo‘lga chiqdim',
      'arrived' => 'Yetib keldim',
      'start' => 'Safarni boshlash',
      'complete' => 'Safarni yakunlash',
      _ => null,
    };
    final rideTitle = switch (ride?['status']) {
      'driver_arriving' => 'Yo‘lovchi tomon ketilmoqda',
      'driver_arrived' => 'Haydovchi yetib keldi',
      'in_progress' => 'Safar davom etmoqda',
      _ => 'Buyurtma qabul qilindi',
    };

    return Scaffold(
      appBar: AppBar(
        title: const Text('Haydovchi rejimi'),
        actions: [
          if (widget.onSignOut != null)
            IconButton(
              onPressed: widget.onSignOut,
              icon: const Icon(Icons.logout),
              tooltip: 'Chiqish',
            ),
          IconButton(
            onPressed: () => showDriverEarnings(context, widget.api),
            tooltip: 'Daromad',
            icon: const Icon(Icons.account_balance_wallet_outlined),
          ),
          IconButton(
            onPressed: () =>
                showRideHistory(context, widget.api, canReport: true),
            tooltip: 'Safar tarixi',
            icon: const Icon(Icons.history),
          ),
          IconButton(
            onPressed: _working ? null : _refresh,
            tooltip: 'Takliflarni yangilash',
            icon: const Icon(Icons.refresh),
          ),
        ],
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.fromLTRB(20, 8, 20, 28),
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 520),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(
                    _availability?['display_name'] as String? ??
                        'Sinov haydovchisi',
                    style: theme.textTheme.headlineMedium,
                  ),
                  const SizedBox(height: 8),
                  Text(status),
                  if (_availability?['location_stale'] == true)
                    const Text(
                      'GPS yangilanmagan. Yangi takliflar vaqtincha kelmaydi.',
                    ),
                  if (_gpsError != null) Text(_gpsError!),
                  const SizedBox(height: 16),
                  if (_working) const LinearProgressIndicator(),
                  if (_error != null) ...[
                    Text(
                      _error!,
                      style: TextStyle(color: theme.colorScheme.error),
                    ),
                    const SizedBox(height: 12),
                  ],
                  if (state == 'offline' || state == 'online')
                    FilledButton.tonal(
                      onPressed: _working
                          ? null
                          : () => _toggle(
                              state == 'online' ? 'offline' : 'online',
                            ),
                      child: Text(
                        state == 'online' ? 'Oflayn bo‘lish' : 'Onlayn bo‘lish',
                      ),
                    ),
                  const SizedBox(height: 12),
                  if (offer != null && ride == null)
                    Card(
                      margin: EdgeInsets.zero,
                      child: Padding(
                        padding: const EdgeInsets.all(16),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            Text(
                              'Yangi taklif',
                              style: theme.textTheme.titleLarge,
                            ),
                            Text(
                              formatFare(offer['fare'] as Json),
                              style: theme.textTheme.headlineSmall,
                            ),
                            Text(
                              '${offer['pickup_area']} · olib ketishgacha taxminan ${offer['distance_m']} m',
                            ),
                            Text(
                              seconds > 0
                                  ? '$seconds soniya qoldi'
                                  : 'Taklif muddati tugadi',
                            ),
                            const SizedBox(height: 12),
                            FilledButton(
                              onPressed: _working || seconds == 0
                                  ? null
                                  : () => _respond(offer, true),
                              child: const Text('Taklifni qabul qilish'),
                            ),
                            OutlinedButton(
                              onPressed: _working || seconds == 0
                                  ? null
                                  : () => _respond(offer, false),
                              child: const Text('Taklifni rad etish'),
                            ),
                          ],
                        ),
                      ),
                    ),
                  if (state == 'online' && offer == null && ride == null)
                    const Text('Yangi taklif kutilmoqda.'),
                  if (ride != null) ...[
                    Text(rideTitle, style: theme.textTheme.titleLarge),
                    const SizedBox(height: 8),
                    Text('Jo‘nash joyi: ${(ride['pickup'] as Json)['label']}'),
                    Text(
                      'Borish joyi: ${(ride['destination'] as Json)['label']}',
                    ),
                    Text(formatFare(ride['booked_fare'] as Json)),
                    const SizedBox(height: 12),
                    if (ride['pickup_pin_locked'] == true)
                      const Text('PIN bloklandi.'),
                    if (rideAction == 'start')
                      TextField(
                        controller: _pin,
                        keyboardType: TextInputType.number,
                        inputFormatters: [
                          FilteringTextInputFormatter.digitsOnly,
                        ],
                        maxLength: 4,
                        obscureText: true,
                        enabled: !_working,
                        decoration: const InputDecoration(
                          labelText: 'Yo‘lovchining PIN kodi',
                        ),
                        onChanged: (_) => setState(
                          () => _actionKeys.remove(_rideKey(ride, 'start')),
                        ),
                      ),
                    if (rideAction != null && actionLabel != null)
                      FilledButton(
                        onPressed:
                            _working ||
                                (rideAction == 'start' && _pin.text.length != 4)
                            ? null
                            : () => _advance(ride, rideAction),
                        child: Text(actionLabel),
                      ),
                  ],
                  if (ride == null && completed != null) ...[
                    const SizedBox(height: 14),
                    Text('Safar yakunlandi', style: theme.textTheme.titleLarge),
                    Text(formatFare(completed['booked_fare'] as Json)),
                    Text(paymentStatus(completed['payment_summary'] as Json?)),
                    OutlinedButton(
                      onPressed: () => showCashReceipt(
                        context,
                        widget.api,
                        completed['id'] as String,
                        canReport: true,
                        onPayment: (payment) {
                          if (mounted && _completed?['id'] == completed['id']) {
                            setState(
                              () => _completed = {
                                ..._completed!,
                                'payment_summary': payment,
                              },
                            );
                          }
                        },
                      ),
                      child: const Text('Naqd to‘lov qaydi'),
                    ),
                  ],
                  const SizedBox(height: 12),
                  Text(
                    widget.useGps
                        ? 'Joylashuv onlayn bo‘lganingizda va shu ekran ochiq turganda yuboriladi.'
                        : 'Sinov rejimi · haydovchi joylashuvi namunaviy.',
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
