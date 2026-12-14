import 'package:material_ui/material_ui.dart';

import 'booking_api.dart';

Future<void> showDriverEarnings(BuildContext context, BookingApi api) =>
    showDialog<void>(
      context: context,
      builder: (_) => _DriverEarnings(api: api),
    );

class _DriverEarnings extends StatefulWidget {
  const _DriverEarnings({required this.api});
  final BookingApi api;

  @override
  State<_DriverEarnings> createState() => _DriverEarningsState();
}

class _DriverEarningsState extends State<_DriverEarnings> {
  late Future<Json> _income = widget.api.earnings();

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: const Text('Haydovchi daromadi'),
    scrollable: true,
    content: SizedBox(
      width: 390,
      child: FutureBuilder<Json>(
        future: _income,
        builder: (context, snapshot) {
          if (snapshot.connectionState != ConnectionState.done) {
            return const LinearProgressIndicator();
          }
          final result = snapshot.data;
          if (result == null) {
            return OutlinedButton(
              onPressed: () => setState(() => _income = widget.api.earnings()),
              child: const Text('Daromadni qayta yuklash'),
            );
          }
          const rows = {
            'gross': 'Jami safar haqi',
            'commission': 'Hisoblangan komissiya',
            'net': 'Komissiyadan keyingi daromad',
            'reported_cash': 'Olingani bildirilgan naqd pul',
            'pending_cash': 'Kutilayotgan naqd pul',
            'disputed_cash': 'Muammo bildirilgan naqd pul',
          };
          return Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                "${result['from']} – ${result['to']} · ${result['trip_count']} safar",
              ),
              const SizedBox(height: 8),
              for (final entry in rows.entries)
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  title: Text(entry.value),
                  subtitle: Text(formatFare(result[entry.key] as Json)),
                ),
            ],
          );
        },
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
