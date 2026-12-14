import 'package:material_ui/material_ui.dart';
import 'package:uuid/uuid.dart';

import 'booking_api.dart';

String paymentStatus(Json? payment) => switch (payment?['status']) {
  'pending' => 'Naqd to‘lov kutilmoqda',
  'collected_reported' => 'Haydovchi naqd pul olganini bildirdi',
  'disputed' => 'Haydovchi to‘lovda muammo bildirgan',
  _ => 'Bu safar uchun to‘lov qaydi yo‘q',
};

Future<void> showCashReceipt(
  BuildContext context,
  BookingApi api,
  String rideId, {
  bool canReport = false,
  ValueChanged<Json>? onPayment,
}) => showDialog<void>(
  context: context,
  builder: (_) => _CashReceipt(
    api: api,
    rideId: rideId,
    canReport: canReport,
    onPayment: onPayment,
  ),
);

class _CashReceipt extends StatefulWidget {
  const _CashReceipt({
    required this.api,
    required this.rideId,
    required this.canReport,
    this.onPayment,
  });

  final BookingApi api;
  final String rideId;
  final bool canReport;
  final ValueChanged<Json>? onPayment;

  @override
  State<_CashReceipt> createState() => _CashReceiptState();
}

class _CashReceiptState extends State<_CashReceipt> {
  final _keys = <bool, String>{};
  Json? _receipt;
  String? _error;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final receipt = await widget.api.receipt(widget.rideId);
      if (!mounted) return;
      setState(() => _receipt = receipt);
      final payment = receipt['payment'] as Json?;
      if (payment != null) widget.onPayment?.call(payment);
    } on BookingError {
      if (mounted) setState(() => _error = 'Safar hisobini yuklab bo‘lmadi.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _report(Json payment, bool collected) async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final key = _keys.putIfAbsent(collected, const Uuid().v4);
      final latest = await widget.api.reportCash(
        payment['id'] as String,
        collected,
        key,
      );
      if (!mounted) return;
      setState(() => _receipt = {..._receipt!, 'payment': latest});
      widget.onPayment?.call(latest);
    } on BookingError catch (error) {
      if (!mounted) return;
      if (error.code == 'cash_report_already_recorded') {
        await _load();
        return;
      }
      setState(
        () => _error = 'To‘lov qaydi yuborilmadi. Qayta urinib ko‘ring.',
      );
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final receipt = _receipt;
    final payment = receipt?['payment'] as Json?;
    return AlertDialog(
      title: const Text('Safar hisobi'),
      scrollable: true,
      content: SizedBox(
        width: 380,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            if (_busy) const LinearProgressIndicator(),
            if (_error != null) Text(_error!),
            if (_error != null && !_busy && receipt == null)
              TextButton(onPressed: _load, child: const Text('Qayta yuklash')),
            if (receipt != null) ...[
              Text(
                formatFare(receipt['fare'] as Json),
                style: Theme.of(context).textTheme.headlineSmall,
              ),
              const SizedBox(height: 8),
              Text(paymentStatus(payment)),
              if (widget.canReport && payment?['status'] == 'pending') ...[
                const SizedBox(height: 12),
                FilledButton(
                  onPressed: _busy ? null : () => _report(payment!, true),
                  child: const Text('Naqd pulni oldim'),
                ),
                OutlinedButton(
                  onPressed: _busy ? null : () => _report(payment!, false),
                  child: const Text('Naqd pul olinmadi'),
                ),
              ],
            ],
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
}
