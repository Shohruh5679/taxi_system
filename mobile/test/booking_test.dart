import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:khiva_taxi_mobile/booking_api.dart';
import 'package:khiva_taxi_mobile/driver_gps.dart';
import 'package:khiva_taxi_mobile/driver_page.dart';
import 'package:khiva_taxi_mobile/main.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  testWidgets('location denial leaves a GPS driver offline', (tester) async {
    final client = MockClient((request) async {
      expect(request.method, 'GET');
      expect(request.url.path, '/api/v1/driver/availability/');
      return http.Response(
        jsonEncode({'state': 'offline', 'version': 1}),
        200,
        headers: {'content-type': 'application/json'},
      );
    });
    await tester.pumpWidget(
      MaterialApp(
        home: DriverPage(
          api: BookingApi(
            Uri.parse('http://127.0.0.1:8000'),
            'driver',
            client: client,
          ),
          visible: true,
          useGps: true,
          gps: const _DeniedGps(),
        ),
      ),
    );
    await tester.pump(const Duration(seconds: 2));
    await tester.pumpAndSettle();
    final online = find.text('Onlayn bo‘lish');
    await tester.ensureVisible(online);
    await tester.tap(online);
    await tester.pumpAndSettle();
    expect(
      find.text('Onlayn bo‘lish uchun joylashuvga ruxsat bering.'),
      findsOneWidget,
    );
    expect(online, findsOneWidget);
  });

  testWidgets('booking retry preserves the key after a lost response', (
    tester,
  ) async {
    final bookKeys = <String>[];
    const pickup = {
      'id': 'start',
      'label': 'Bekat A',
      'lat': 41.37,
      'lng': 60.35,
    };
    const destination = {
      'id': 'end',
      'label': 'Bekat B',
      'lat': 41.38,
      'lng': 60.36,
    };
    const fare = {'amount_minor': 660000, 'currency': 'UZS'};
    http.Response json(Object data) => http.Response(
      jsonEncode(data),
      200,
      headers: {'content-type': 'application/json'},
    );
    final client = MockClient((request) async {
      switch (request.url.path) {
        case '/api/v1/realtime/tickets/':
          return http.Response(
            '{"error":{"code":"realtime_unavailable"}}',
            503,
          );
        case '/api/v1/rides/active/':
          return json({'ride': null});
        case '/api/v1/service-areas/':
          return json({
            'results': [
              {
                'id': 'khiva',
                'pickup_points': [pickup, destination],
              },
            ],
          });
        case '/api/v1/ride-categories/':
          return json({
            'results': [
              {'id': 'standard', 'label': 'Standart'},
            ],
          });
        case '/api/v1/fare-quotes/':
          return json({
            'quote_id': 'quote',
            'fare': fare,
            'distance_m': 2400,
            'duration_s': 420,
            'expires_at': DateTime.now()
                .add(const Duration(minutes: 2))
                .toIso8601String(),
          });
        case '/api/v1/rides/':
          bookKeys.add(request.headers['Idempotency-Key']!);
          expect(jsonDecode(request.body), {'quote_id': 'quote'});
          if (bookKeys.length == 1) throw http.ClientException('Lost response');
          return json({
            'id': 'ride',
            'version': 2,
            'pickup': pickup,
            'destination': destination,
            'booked_fare': fare,
          });
        case '/api/v1/rides/ride/':
          return json({
            'id': 'ride',
            'version': 3,
            'status': 'accepted',
            'pickup': pickup,
            'destination': destination,
            'booked_fare': fare,
            'driver': {
              'display_name': 'Aziz',
              'vehicle': 'Chevrolet Cobalt',
              'plate': 'DEMO 01',
            },
          });
        default:
          throw StateError('Unexpected request: ${request.url.path}');
      }
    });

    await tester.pumpWidget(
      KhivaApp(
        api: BookingApi(
          Uri.parse('http://127.0.0.1:8000'),
          'test-token',
          client: client,
        ),
      ),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('Jo‘nash joyi')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Bekat A').last);
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('Borish joyi')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Bekat B').last);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Narxni ko‘rish'));
    await tester.pumpAndSettle();
    expect(find.text('6 600 so‘m'), findsOneWidget);

    final confirm = find.text('Buyurtmani tasdiqlash');
    await tester.ensureVisible(confirm);
    await tester.tap(confirm);
    await tester.pumpAndSettle();
    expect(
      find.text('Server javob bermadi. Qayta urinib ko‘ring.'),
      findsOneWidget,
    );
    final retry = find.text('Qayta yuborish');
    await tester.ensureVisible(retry);
    await tester.tap(retry);
    await tester.pumpAndSettle();
    expect(bookKeys, [bookKeys.first, bookKeys.first]);
    await tester.pump(const Duration(seconds: 2));
    await tester.pumpAndSettle();
    expect(find.text('Haydovchi tayinlandi'), findsOneWidget);
  });
}

class _DeniedGps extends DriverGps {
  const _DeniedGps();

  @override
  Future<Json> sample({required bool askPermission}) async {
    expect(askPermission, isTrue);
    throw const BookingError('gps_permission_required');
  }
}
