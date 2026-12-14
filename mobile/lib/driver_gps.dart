import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:geolocator/geolocator.dart';

import 'booking_api.dart';

class DriverGps {
  const DriverGps();

  Future<Json> sample({required bool askPermission}) async {
    try {
      if (!await Geolocator.isLocationServiceEnabled()) {
        throw const BookingError('gps_service_disabled');
      }
      var permission = await Geolocator.checkPermission();
      if (askPermission && permission == LocationPermission.denied) {
        permission = await Geolocator.requestPermission();
      }
      if (permission == LocationPermission.deniedForever) {
        throw const BookingError('gps_permission_permanent');
      }
      if (permission == LocationPermission.denied) {
        throw const BookingError('gps_permission_required');
      }
      final fix = !kIsWeb && defaultTargetPlatform == TargetPlatform.android
          ? await _androidFix(askPermission)
          : await Geolocator.getCurrentPosition(
              locationSettings: const LocationSettings(
                accuracy: LocationAccuracy.high,
                timeLimit: Duration(seconds: 10),
              ),
            );
      if (!_hasUsableAccuracy(fix)) {
        throw const BookingError('gps_inaccurate');
      }
      return {
        'point': {
          'lat': double.parse(fix.latitude.toStringAsFixed(7)),
          'lng': double.parse(fix.longitude.toStringAsFixed(7)),
        },
        'accuracy_m': double.parse(fix.accuracy.toStringAsFixed(2)),
        'recorded_at': fix.timestamp.toUtc().toIso8601String(),
      };
    } on TimeoutException {
      throw const BookingError('gps_timeout');
    } on LocationServiceDisabledException {
      throw const BookingError('gps_service_disabled');
    } on PermissionDeniedException {
      throw const BookingError('gps_permission_required');
    } on UnsupportedError {
      throw const BookingError('gps_unavailable');
    }
  }

  Future<Position> _androidFix(bool goingOnline) {
    // Keep listening when Android delivers a coarse or cached fix first.
    return Geolocator.getPositionStream(
          locationSettings: AndroidSettings(
            accuracy: LocationAccuracy.high,
            forceLocationManager: true,
            intervalDuration: const Duration(seconds: 2),
          ),
        )
        .where(
          (fix) =>
              fix.hasAccuracy &&
              _hasUsableAccuracy(fix) &&
              DateTime.now().difference(fix.timestamp) <
                  const Duration(seconds: 20),
        )
        .timeout(Duration(seconds: goingOnline ? 45 : 12))
        .first;
  }

  bool _hasUsableAccuracy(Position fix) =>
      fix.accuracy.isFinite && fix.accuracy >= 0 && fix.accuracy <= 100;
}
