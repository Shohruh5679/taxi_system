import 'package:flutter/foundation.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:geolocator/geolocator.dart';
import 'package:khiva_taxi_mobile/driver_gps.dart';

void main() {
  test('Android waits for a recent fix with known usable accuracy', () async {
    final platform = GeolocatorPlatform.instance;
    final target = debugDefaultTargetPlatformOverride;
    addTearDown(() {
      GeolocatorPlatform.instance = platform;
      debugDefaultTargetPlatformOverride = target;
    });
    final now = DateTime.now().toUtc();
    debugDefaultTargetPlatformOverride = TargetPlatform.android;
    GeolocatorPlatform.instance = _PositionStream([
      _fix(now, accuracy: 0, hasAccuracy: false),
      _fix(now, accuracy: 180),
      _fix(now.subtract(const Duration(seconds: 40)), accuracy: 5),
      _fix(now, accuracy: 18),
    ]);

    final sample = await const DriverGps().sample(askPermission: true);
    expect(sample['accuracy_m'], 18);
    expect(sample['recorded_at'], now.toIso8601String());
  });
}

Position _fix(
  DateTime timestamp, {
  required double accuracy,
  bool hasAccuracy = true,
}) {
  return Position(
    latitude: 41.3782,
    longitude: 60.3592,
    timestamp: timestamp,
    accuracy: accuracy,
    hasAccuracy: hasAccuracy,
    altitude: 0,
    altitudeAccuracy: 0,
    heading: 0,
    headingAccuracy: 0,
    speed: 0,
    speedAccuracy: 0,
  );
}

class _PositionStream extends GeolocatorPlatform {
  _PositionStream(this.fixes);

  final List<Position> fixes;

  @override
  Future<bool> isLocationServiceEnabled() async => true;

  @override
  Future<LocationPermission> checkPermission() async =>
      LocationPermission.whileInUse;

  @override
  Stream<Position> getPositionStream({LocationSettings? locationSettings}) {
    expect(locationSettings, isA<AndroidSettings>());
    return Stream.fromIterable(fixes);
  }
}
