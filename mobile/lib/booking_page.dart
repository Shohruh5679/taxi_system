import 'dart:async';

import 'package:material_ui/material_ui.dart';
import 'package:uuid/uuid.dart';

import 'booking_api.dart';
import 'cash_payment.dart';
import 'ride_history.dart';
import 'ride_map.dart';
import 'ride_updates.dart';

class BookingPage extends StatefulWidget {
  const BookingPage({
    super.key,
    required this.api,
    this.visible = true,
    this.onSignOut,
  });
  final BookingApi api;
  final bool visible;
  final VoidCallback? onSignOut;

  @override
  State<BookingPage> createState() => _BookingPageState();
}

class _BookingPageState extends State<BookingPage> {
  final _uuid = const Uuid();
  List<Json> _stops = [];
  Json? _category, _pickup, _destination, _quote, _ride, _completed;
  String? _quoteKey, _bookKey, _cancelKey, _message;
  Timer? _expiry;
  Timer? _poll;
  late final RideUpdates _updates;
  late final AppLifecycleListener _lifecycle;
  int _pollTick = 0;
  bool _busy = false;
  bool _polling = false;

  @override
  void initState() {
    super.initState();
    _updates = RideUpdates(widget.api, () => unawaited(_pollRide()));
    _lifecycle = AppLifecycleListener(onStateChange: (_) => _watchRide());
    unawaited(_refresh());
    _poll = Timer.periodic(const Duration(seconds: 2), (_) {
      if (++_pollTick % 3 == 0 || !_updates.connected) unawaited(_pollRide());
    });
  }

  bool get _foreground {
    final lifecycle = WidgetsBinding.instance.lifecycleState;
    return widget.visible &&
        (lifecycle == null || lifecycle == AppLifecycleState.resumed);
  }

  void _watchRide() {
    final id = _ride?['id'] as String?;
    _updates.watch(_foreground ? id : null);
  }

  @override
  void didUpdateWidget(covariant BookingPage oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.visible != widget.visible) _watchRide();
  }

  @override
  void dispose() {
    _expiry?.cancel();
    _poll?.cancel();
    _lifecycle.dispose();
    _updates.watch(null);
    widget.api.close();
    super.dispose();
  }

  Future<void> _pollRide() async {
    final pending =
        (_completed?['payment_summary'] as Json?)?['status'] == 'pending';
    final watched = _ride ?? (pending ? _completed : null);
    final id = watched?['id'] as String?;
    if (!_foreground || _busy || _polling || id == null) {
      return;
    }
    _polling = true;
    try {
      final latest = await widget.api.ride(id);
      if (!mounted || _busy || (_ride?['id'] ?? _completed?['id']) != id) {
        return;
      }
      final status = latest['status'];
      if (status == 'completed') {
        setState(() {
          _ride = null;
          _cancelKey = null;
          _completed = latest;
          _message = null;
        });
      } else if (status == 'no_driver_found' || status == 'cancelled') {
        setState(() {
          _ride = null;
          _cancelKey = null;
          _message = status == 'no_driver_found'
              ? 'Haydovchi topilmadi. Yangi buyurtma berishingiz mumkin.'
              : 'Buyurtma bekor qilindi.';
        });
      } else if ((latest['version'] as int) >= (_ride!['version'] as int)) {
        setState(() {
          if (latest['version'] != _ride!['version']) _cancelKey = null;
          _ride = latest;
        });
      }
    } on BookingError {
      // Keep the last confirmed status during a transient polling error.
    } finally {
      _polling = false;
      if (mounted) _watchRide();
    }
  }

  Future<void> _run(Future<void> Function() operation) async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _message = null;
    });
    try {
      await operation();
    } on BookingError catch (error) {
      if (!mounted) return;
      setState(() {
        if (error.code == 'quote_expired') _clearQuote();
        _message = switch (error.code) {
          'missing_token' ||
          'authentication_required' => 'Sessiya yaroqsiz. Qayta kiring.',
          'network_unavailable' =>
            'Server javob bermadi. Qayta urinib ko‘ring.',
          'quote_expired' => 'Narx muddati tugadi. Yangidan narx oling.',
          'outside_service_area' => 'Bu manzil sinov hududidan tashqarida.',
          'route_unavailable' => 'Bu bekatlar orasida avtomobil marshruti topilmadi. Boshqa bekatlarni tanlang.',
          'routing_unavailable' => 'Marshrutni hisoblab bo‘lmadi. Birozdan keyin qayta urinib ko‘ring.',
          'area_unavailable' ||
          'category_unavailable' => 'Sinov tarifi mavjud emas.',
          'active_ride_exists' ||
          'quote_already_booked' ||
          'ride_changed' => 'Buyurtma holati o‘zgardi. Holatni yangilang.',
          _ => 'So‘rov bajarilmadi. Qayta urinib ko‘ring.',
        };
      });
    } finally {
      if (mounted) {
        setState(() => _busy = false);
        _watchRide();
      }
    }
  }

  Future<void> _refresh() => _run(() async {
    final active = await widget.api.activeRide();
    if (!mounted) return;
    setState(() {
      _ride = active;
      _cancelKey = null;
      if (active != null) _clearQuote();
    });
    if (_category != null) return;
    final areas = await widget.api.areas();
    if (areas.isEmpty) throw const BookingError('area_unavailable');
    final area = areas.first;
    final categories = await widget.api.categories(area['id'] as String);
    final stops = (area['pickup_points'] as List).cast<Json>();
    if (categories.isEmpty || stops.length < 2) {
      throw const BookingError('area_unavailable');
    }
    if (!mounted) return;
    setState(() {
      _category = categories.first;
      _stops = stops;
    });
  });

  void _clearQuote() {
    _expiry?.cancel();
    _quote = null;
    _quoteKey = null;
    _bookKey = null;
  }

  void _setStop(bool pickup, Json? stop) => setState(() {
    if (pickup) {
      _pickup = stop;
    } else {
      _destination = stop;
    }
    _clearQuote();
    _message = null;
  });

  bool get _validRoute =>
      _pickup != null &&
      _destination != null &&
      _pickup!['id'] != _destination!['id'];

  Future<void> _fetchQuote() => _run(() async {
    final result = await widget.api.quote(
      _pickup!,
      _destination!,
      _category!['id'] as String,
      _quoteKey ??= _uuid.v4(),
    );
    if (!mounted) return;
    final untilExpiry = DateTime.parse(result['expires_at'] as String)
        .difference(DateTime.now());
    if (untilExpiry <= Duration.zero) throw const BookingError('quote_expired');
    setState(() => _quote = result);
    _expiry?.cancel();
    _expiry = Timer(untilExpiry, () {
      if (!mounted || _ride != null) return;
      setState(() {
        if (_bookKey == null) {
          _clearQuote();
          _message = 'Narx muddati tugadi. Yangi narx oling.';
        } else {
          _message =
              'Buyurtma javobi kelmasa, qayta yuborib holatini tekshiring.';
        }
      });
    });
  });

  Future<void> _book() => _run(() async {
    final ride = await widget.api.book(
      _quote!['quote_id'] as String,
      _bookKey ??= _uuid.v4(),
    );
    if (!mounted) return;
    setState(() {
      _ride = ride;
      _clearQuote();
    });
  });

  Future<void> _cancel() => _run(() async {
    final ride = _ride!;
    await widget.api.cancel(
      ride['id'] as String,
      ride['version'] as int,
      _cancelKey ??= _uuid.v4(),
    );
    if (!mounted) return;
    setState(() {
      _ride = null;
      _cancelKey = null;
      _message = 'Buyurtma bekor qilindi.';
    });
  });

  Widget _stopField(String label, IconData icon, Json? value, bool pickup) {
    return DropdownButtonFormField<Json>(
      key: ValueKey(label),
      initialValue: value,
      isExpanded: true,
      decoration: InputDecoration(labelText: label, prefixIcon: Icon(icon)),
      items: [
        for (final stop in _stops)
          DropdownMenuItem(value: stop, child: Text(stop['label'] as String)),
      ],
      onChanged: _busy || _bookKey != null
          ? null
          : (stop) => _setStop(pickup, stop),
    );
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final quote = _quote;
    final ride = _ride;
    final driver = ride?['driver'] as Json?;
    final pin = ride?['pickup_pin'] as String?;
    final completed = _completed;
    final rideStatus = switch (ride?['status']) {
      'offered' => 'Haydovchiga taklif yuborildi.',
      'accepted' => 'Haydovchi buyurtmani qabul qildi.',
      'driver_arriving' => 'Haydovchi yo‘lda.',
      'driver_arrived' => 'Haydovchi yetib keldi.',
      'in_progress' => 'Safar boshlandi.',
      _ => 'Haydovchi qidirilmoqda…',
    };
    return Scaffold(
      appBar: AppBar(
        title: const Text('Xiva Taxi'),
        actions: [
          if (widget.onSignOut != null)
            IconButton(
              onPressed: widget.onSignOut,
              icon: const Icon(Icons.logout),
              tooltip: 'Chiqish',
            ),
          IconButton(
            onPressed: () => showRideHistory(context, widget.api),
            tooltip: 'Safar tarixi',
            icon: const Icon(Icons.history),
          ),
          IconButton(
            onPressed: _busy ? null : _refresh,
            tooltip: 'Holatni yangilash',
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
                    'Safaringiz qayerga?',
                    style: theme.textTheme.headlineMedium,
                  ),
                  const SizedBox(height: 8),
                  const Text(
                    'Sinov muhiti. Manzillar va narxlar namuna uchun.',
                  ),
                  const SizedBox(height: 20),
                  if (_busy) const LinearProgressIndicator(),
                  if (_message != null) ...[
                    const SizedBox(height: 12),
                    Text(_message!),
                  ],
                  if (ride == null &&
                      completed == null &&
                      _category == null &&
                      !_busy)
                    OutlinedButton(
                      onPressed: _refresh,
                      child: const Text('Qayta yuklash'),
                    ),
                  if (ride == null &&
                      completed == null &&
                      _category != null) ...[
                    const SizedBox(height: 12),
                    _stopField(
                      'Jo‘nash joyi',
                      Icons.my_location,
                      _pickup,
                      true,
                    ),
                    const SizedBox(height: 12),
                    _stopField(
                      'Borish joyi',
                      Icons.place_outlined,
                      _destination,
                      false,
                    ),
                    const SizedBox(height: 16),
                    if (quote == null)
                      FilledButton(
                        onPressed: _busy || !_validRoute ? null : _fetchQuote,
                        child: const Text('Narxni ko‘rish'),
                      ),
                    if (quote != null)
                      _summary(
                        title: '${_category!['label']} · naqd to‘lov',
                        details:
                            '${((quote['distance_m'] as int) / 1000).toStringAsFixed(1)} km'
                            ' · ${((quote['duration_s'] as int) / 60).ceil()} daqiqa',
                        fare: formatFare(quote['fare'] as Json),
                        action: FilledButton(
                          onPressed: _busy ? null : _book,
                          child: Text(
                            _bookKey == null
                                ? 'Buyurtmani tasdiqlash'
                                : 'Qayta yuborish',
                          ),
                        ),
                      ),
                  ],
                  if (ride != null)
                    _summary(
                      title: driver == null
                          ? 'Buyurtma saqlandi'
                          : 'Haydovchi tayinlandi',
                      details:
                          "${(ride['pickup'] as Json)['label']} → ${(ride['destination'] as Json)['label']}"
                          '\n$rideStatus'
                          "${driver == null ? '' : "\n${driver['display_name']} · ${driver['vehicle']} · ${driver['plate']}"}"
                          "${pin == null ? '' : '\nHaydovchiga ayting: PIN $pin'}"
                          "${ride['pickup_pin_locked'] == true ? '\nPIN urinishlari tugadi.' : ''}",
                      fare: formatFare(ride['booked_fare'] as Json),
                      action: ride['status'] == 'in_progress'
                          ? null
                          : OutlinedButton(
                              onPressed: _busy ? null : _cancel,
                              child: const Text('Buyurtmani bekor qilish'),
                            ),
                    ),
                  if (ride?['tracking'] is Json) ...[
                    const SizedBox(height: 18),
                    RideMap(ride: ride!),
                  ],
                  if (completed != null)
                    _summary(
                      title: 'Safar yakunlandi',
                      details:
                          "${(completed['pickup'] as Json)['label']} → ${(completed['destination'] as Json)['label']}"
                          "\n${paymentStatus(completed['payment_summary'] as Json?)}",
                      fare: formatFare(completed['booked_fare'] as Json),
                      action: Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          OutlinedButton(
                            onPressed: () => showCashReceipt(
                              context,
                              widget.api,
                              completed['id'] as String,
                            ),
                            child: const Text('Safar hisobini ko‘rish'),
                          ),
                          FilledButton(
                            onPressed: () => setState(() => _completed = null),
                            child: const Text('Yangi buyurtma'),
                          ),
                        ],
                      ),
                    ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _summary({
    required String title,
    required String details,
    required String fare,
    required Widget? action,
  }) {
    final theme = Theme.of(context);
    return Card(
      margin: EdgeInsets.zero,
      elevation: 0,
      color: theme.colorScheme.surfaceContainerHigh,
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(title, style: theme.textTheme.titleMedium),
            const SizedBox(height: 6),
            Text(fare, style: theme.textTheme.headlineSmall),
            const SizedBox(height: 8),
            Text(details),
            if (action != null) ...[const SizedBox(height: 12), action],
          ],
        ),
      ),
    );
  }
}
