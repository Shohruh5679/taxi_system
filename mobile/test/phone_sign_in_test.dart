import 'dart:convert';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:khiva_taxi_mobile/booking_api.dart';
import 'package:khiva_taxi_mobile/main.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  testWidgets('phone sign-in opens the server-assigned driver screen', (
    tester,
  ) async {
    FlutterSecureStorage.setMockInitialValues({});
    final paths = <String>[];
    final client = MockClient((request) async {
      final path = request.url.path;
      paths.add(path);
      expect(request.headers.containsKey('Authorization'), isFalse);
      final input = jsonDecode(request.body);
      final Map<String, Object> result;
      if (path.endsWith('/otp/request/')) {
        expect(input, {'phone': '+998901234567'});
        result = {'challenge_id': 'test-challenge', 'resend_in': 60};
      } else {
        expect(path, '/api/v1/auth/otp/verify/');
        expect(input, {'challenge_id': 'test-challenge', 'code': '123456'});
        result = {
          'access': 'test-access',
          'refresh': 'test-refresh',
          'role': 'driver',
          'access_expires_in': 300,
        };
      }
      return http.Response(jsonEncode(result), 200);
    });
    await tester.pumpWidget(
      KhivaApp(
        api: BookingApi(
          Uri.parse('https://api.example.test'),
          '',
          client: client,
        ),
      ),
    );
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField), '901234567');
    await tester.pump();
    await tester.tap(find.text('SMS kodini yuborish'));
    await tester.pumpAndSettle();
    expect(find.text('SMS kodini kiriting'), findsOneWidget);
    await tester.enterText(find.byType(TextField), '123456');
    await tester.pump();
    await tester.tap(find.text('Kirish'));
    await tester.pumpAndSettle();
    expect(find.text('Haydovchi rejimi'), findsOneWidget);
    expect(
      await const FlutterSecureStorage().read(
        key: 'khiva.refresh.https://api.example.test',
      ),
      'test-refresh',
    );
    expect(paths, ['/api/v1/auth/otp/request/', '/api/v1/auth/otp/verify/']);
  });
}
