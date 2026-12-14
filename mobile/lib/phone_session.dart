import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import 'booking_api.dart';

class PhoneSession {
  PhoneSession(this.api);

  final BookingApi api;
  static const _storage = FlutterSecureStorage();
  Json? _tokens;
  DateTime? _accessExpiry;
  Future<void>? _rotation;
  bool _ending = false;

  String? get role => _tokens?['role'] as String?;

  String? get _storageKey =>
      !kIsWeb &&
          (defaultTargetPlatform == TargetPlatform.android ||
              defaultTargetPlatform == TargetPlatform.iOS)
      ? 'khiva.refresh.${api.origin.origin}'
      : null;

  Future<void> restore() async {
    final key = _storageKey;
    if (key == null) return;
    String? saved;
    try {
      saved = await _storage.read(key: key);
    } on PlatformException {
      return;
    }
    if (saved == null) return;
    try {
      await accept(await api.refreshSession(saved));
    } on BookingError catch (error) {
      if (error.code != 'session_invalid') rethrow;
      await clear();
    }
  }

  Future<void> accept(Json tokens) async {
    if (tokens['access'] is! String ||
        tokens['refresh'] is! String ||
        tokens['access_expires_in'] is! int ||
        !['driver', 'passenger'].contains(tokens['role'])) {
      throw const BookingError('request_failed');
    }
    _tokens = tokens;
    _accessExpiry = DateTime.now().add(
      Duration(seconds: tokens['access_expires_in'] as int),
    );
    final key = _storageKey;
    if (key != null) {
      try {
        await _storage.write(key: key, value: tokens['refresh'] as String);
      } on PlatformException {
        // The active session can still be used in memory.
      }
    }
  }

  Future<String> accessToken() async {
    final tokens = _tokens;
    if (tokens == null || _ending) throw const BookingError('session_invalid');
    if (_accessExpiry!.difference(DateTime.now()) <
        const Duration(seconds: 30)) {
      await (_rotation ??= _rotate(tokens['refresh'] as String));
    }
    if (_tokens == null || _ending) throw const BookingError('session_invalid');
    return _tokens!['access'] as String;
  }

  Future<void> _rotate(String refresh) async {
    try {
      await accept(await api.refreshSession(refresh));
    } finally {
      _rotation = null;
    }
  }

  Future<void> logout() async {
    _ending = true;
    try {
      await _rotation;
      final refresh = _tokens?['refresh'] as String?;
      if (refresh != null) await api.logout(refresh);
      await clear();
    } finally {
      _ending = false;
    }
  }

  Future<void> clear() async {
    _tokens = null;
    _accessExpiry = null;
    final key = _storageKey;
    if (key != null) {
      try {
        await _storage.delete(key: key);
      } on PlatformException {
        // A revoked refresh token cannot be used to open the app again.
      }
    }
  }
}
