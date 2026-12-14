import 'package:material_ui/material_ui.dart';

import 'booking_api.dart';
import 'cash_payment.dart';

Future<void> showRideHistory(
  BuildContext context,
  BookingApi api, {
  bool canReport = false,
}) => showDialog<void>(
  context: context,
  builder: (_) => _RideHistory(api: api, canReport: canReport),
);

class _RideHistory extends StatefulWidget {
  const _RideHistory({required this.api, required this.canReport});
  final BookingApi api;
  final bool canReport;

  @override
  State<_RideHistory> createState() => _RideHistoryState();
}

class _RideHistoryState extends State<_RideHistory> {
  final _rides = <Json>[];
  String? _cursor;
  bool _loading = false;
  bool _failed = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _failed = false;
    });
    try {
      final page = await widget.api.completedRides(cursor: _cursor);
      if (!mounted) return;
      setState(() {
        _rides.addAll((page['results'] as List).cast<Json>());
        _cursor = page['next_cursor'] as String?;
      });
    } on BookingError {
      if (mounted) setState(() => _failed = true);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  String _completedAt(Json ride) {
    final timestamp = (ride['timestamps'] as Json)['completed_at'] as String;
    final date = DateTime.parse(timestamp).toLocal();
    String two(int value) => value.toString().padLeft(2, '0');
    return '${two(date.day)}.${two(date.month)}.${date.year} · ${two(date.hour)}:${two(date.minute)}';
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: const Text('Safar tarixi'),
    scrollable: true,
    content: SizedBox(
      width: 420,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (final ride in _rides)
            ListTile(
              contentPadding: EdgeInsets.zero,
              onTap: () => showCashReceipt(
                context,
                widget.api,
                ride['id'] as String,
                canReport: widget.canReport,
                onPayment: (payment) {
                  if (mounted) {
                    setState(() => ride['payment_summary'] = payment);
                  }
                },
              ),
              title: Text(
                "${(ride['pickup'] as Json)['label']} → ${(ride['destination'] as Json)['label']}",
              ),
              subtitle: Text(
                "${formatFare(ride['booked_fare'] as Json)} · ${_completedAt(ride)}"
                "\n${paymentStatus(ride['payment_summary'] as Json?)}",
              ),
            ),
          if (_loading) const LinearProgressIndicator(),
          if (_failed) const Text('Tarix yuklanmadi.'),
          if (!_loading && !_failed && _rides.isEmpty)
            const Text('Hali yakunlangan safar yo‘q.'),
          if (!_loading && (_failed || _cursor != null))
            OutlinedButton(
              onPressed: _load,
              child: Text(_failed ? 'Qayta urinish' : 'Ko‘proq'),
            ),
        ],
      ),
    ),
    actions: [
      TextButton(
        onPressed: () => Navigator.of(context).pop(),
        child: const Text('Yopish'),
      ),
    ],
  );
}
