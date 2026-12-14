import 'package:flutter/foundation.dart';
import 'package:material_ui/material_ui.dart';

import 'booking_api.dart';
import 'booking_page.dart';
import 'driver_page.dart';
import 'phone_sign_in.dart';

void main() {
  const origin = String.fromEnvironment(
    'KHIVA_API_URL',
    defaultValue: 'http://127.0.0.1:8000',
  );
  const token = String.fromEnvironment('KHIVA_DEMO_TOKEN');
  const driverToken = String.fromEnvironment('KHIVA_DEMO_DRIVER_TOKEN');
  const locationMode = String.fromEnvironment(
    'KHIVA_LOCATION_MODE',
    defaultValue: 'auto',
  );
  final useGps =
      locationMode == 'gps' ||
      (locationMode == 'auto' &&
          !kIsWeb &&
          defaultTargetPlatform == TargetPlatform.android);
  final uri = Uri.parse(origin);
  runApp(
    KhivaApp(
      api: BookingApi(uri, token),
      driverApi: driverToken.isEmpty ? null : BookingApi(uri, driverToken),
      useGps: useGps,
    ),
  );
}

class KhivaApp extends StatelessWidget {
  const KhivaApp({
    super.key,
    required this.api,
    this.driverApi,
    this.useGps = false,
  });

  final BookingApi api;
  final BookingApi? driverApi;
  final bool useGps;

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Xiva Taxi',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        useMaterial3: true,
        colorScheme: ColorScheme.fromSeed(
          seedColor: const Color(0xFF12675C),
          surface: const Color(0xFFF7F6F0),
        ),
        inputDecorationTheme: const InputDecorationTheme(
          border: OutlineInputBorder(),
        ),
      ),
      home: api.token.isEmpty
          ? PhoneSignIn(api: api, useGps: useGps)
          : driverApi == null
          ? BookingPage(api: api)
          : _DemoTabs(passenger: api, driver: driverApi!, useGps: useGps),
    );
  }
}

class _DemoTabs extends StatefulWidget {
  const _DemoTabs({
    required this.passenger,
    required this.driver,
    required this.useGps,
  });
  final BookingApi passenger;
  final BookingApi driver;
  final bool useGps;

  @override
  State<_DemoTabs> createState() => _DemoTabsState();
}

class _DemoTabsState extends State<_DemoTabs> {
  int _selected = 0;

  @override
  Widget build(BuildContext context) => Scaffold(
    body: IndexedStack(
      index: _selected,
      children: [
        BookingPage(api: widget.passenger, visible: _selected == 0),
        DriverPage(
          api: widget.driver,
          visible: _selected == 1,
          useGps: widget.useGps,
        ),
      ],
    ),
    bottomNavigationBar: NavigationBar(
      selectedIndex: _selected,
      onDestinationSelected: (index) => setState(() => _selected = index),
      destinations: const [
        NavigationDestination(
          icon: Icon(Icons.person_outline),
          label: 'Yo‘lovchi',
        ),
        NavigationDestination(
          icon: Icon(Icons.directions_car_outlined),
          label: 'Haydovchi',
        ),
      ],
    ),
  );
}
