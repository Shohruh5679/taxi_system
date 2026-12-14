import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

typedef Json = Map<String, dynamic>;

class BookingError implements Exception {
  const BookingError(this.code, {this.remainingAttempts});
  final String code;
  final int? remainingAttempts;
}

class BookingApi {
  BookingApi(
    this.origin,
    this.token, {
    http.Client? client,
    this.accessToken,
    this.onSessionInvalid,
  }) : _client = client ?? http.Client();

  final Uri origin;
  final String token;
  final Future<String> Function()? accessToken;
  final void Function()? onSessionInvalid;
  final http.Client _client;

  void close() => _client.close();

  Future<Json> _request(
    String path, {
    Json? body,
    String? key,
    bool put = false,
    bool signedIn = true,
    Map<String, String>? query,
  }) async {
    if (!signedIn &&
        origin.scheme != 'https' &&
        !(origin.scheme == 'http' &&
            ['127.0.0.1', 'localhost', '10.0.2.2'].contains(origin.host))) {
      throw const BookingError('connection_insecure');
    }
    final bearer = signedIn
        ? await (accessToken?.call() ?? Future.value(token))
        : '';
    if (signedIn && bearer.isEmpty) throw const BookingError('missing_token');
    final uri = origin.replace(path: '/api/v1/$path', queryParameters: query);
    final headers = {
      if (signedIn) 'Authorization': 'Bearer $bearer',
      'Accept': 'application/json',
      'Idempotency-Key': ?key,
      if (body != null) 'Content-Type': 'application/json',
    };
    try {
      final response =
          await (body == null
                  ? _client.get(uri, headers: headers)
                  : put
                  ? _client.put(uri, headers: headers, body: jsonEncode(body))
                  : _client.post(uri, headers: headers, body: jsonEncode(body)))
              .timeout(const Duration(seconds: 12));
      final data = jsonDecode(utf8.decode(response.bodyBytes)) as Json;
      if (response.statusCode >= 400) {
        if (signedIn && response.statusCode == 401) onSessionInvalid?.call();
        final error = data['error'] as Json?;
        throw BookingError(
          error?['code'] as String? ?? 'request_failed',
          remainingAttempts: error?['remaining_attempts'] as int?,
        );
      }
      return data;
    } on http.ClientException {
      throw const BookingError('network_unavailable');
    } on TimeoutException {
      throw const BookingError('network_unavailable');
    } on FormatException {
      throw const BookingError('request_failed');
    } on TypeError {
      throw const BookingError('request_failed');
    }
  }

  Future<Json> requestCode(String phone) =>
      _request('auth/otp/request/', signedIn: false, body: {'phone': phone});

  Future<Json> verifyCode(String challengeId, String code) => _request(
    'auth/otp/verify/',
    signedIn: false,
    body: {'challenge_id': challengeId, 'code': code},
  );

  Future<Json> refreshSession(String refresh) =>
      _request('auth/refresh/', signedIn: false, body: {'refresh': refresh});

  Future<void> logout(String refresh) async {
    await _request('auth/logout/', signedIn: false, body: {'refresh': refresh});
  }

  Future<List<Json>> areas() async =>
      ((await _request('service-areas/'))['results'] as List).cast<Json>();

  Future<List<Json>> categories(String area) async =>
      ((await _request('ride-categories/', query: {'area_id': area}))['results']
              as List)
          .cast<Json>();

  Future<Json?> activeRide() async {
    final response = await _request('rides/active/');
    return response.containsKey('ride') ? response['ride'] as Json? : response;
  }

  Future<Json> ride(String id) => _request('rides/$id/');

  Future<Uri> rideSocketUri(String rideId) async {
    final result = await _request(
      'realtime/tickets/',
      body: {'ride_id': rideId},
    );
    final ticket = result['ticket'];
    if (ticket is! String) throw const BookingError('realtime_unavailable');
    return origin.replace(
      scheme: origin.scheme == 'https' ? 'wss' : 'ws',
      path: '/ws/rides/$rideId/',
      queryParameters: {'ticket': ticket},
    );
  }

  Future<Json> receipt(String rideId) => _request('rides/$rideId/receipt/');

  Future<Json> earnings() => _request('driver/earnings/');

  Future<Json> reportCash(String paymentId, bool collected, String key) =>
      _request(
        'payments/$paymentId/cash-report/',
        key: key,
        body: {
          'collected': collected,
          if (!collected) 'reason': 'cash_not_received',
        },
      );

  Future<Json> completedRides({String? cursor}) =>
      _request('rides/', query: {'status': 'completed', 'cursor': ?cursor});

  Future<Json> driverRideAction(
    Json ride,
    String action,
    String key, {
    String? pin,
  }) => _request(
    'rides/${ride['id']}/$action/',
    key: key,
    body: {'expected_version': ride['version'], 'pickup_pin': ?pin},
  );

  Future<Json> availability() => _request('driver/availability/');

  Future<Json> setAvailability(
    String state,
    int version,
    String key, {
    Json? initialLocation,
  }) => _request(
    'driver/availability/',
    body: {
      'state': state,
      'version': version,
      'initial_location': ?initialLocation,
    },
    key: key,
    put: true,
  );

  Future<Json> sendPosition(String epoch, int sequence, Json fix) => _request(
    'driver/location/',
    body: {'tracking_epoch': epoch, 'seq': sequence, ...fix},
  );

  Future<Json?> pendingOffer() async {
    final response = await _request('driver/offers/');
    return (response['results'] as List).cast<Json>().firstOrNull;
  }

  Future<Json> respondToOffer(
    Json offer, {
    required bool accept,
    required String key,
  }) => _request(
    'driver/offers/${offer['id']}/${accept ? 'accept' : 'reject'}/',
    key: key,
    body: {'expected_version': offer['ride_version']},
  );

  Future<Json> quote(
    Json pickup,
    Json destination,
    String category,
    String key,
  ) {
    Json point(Json source) => {
      'lat': source['lat'],
      'lng': source['lng'],
      'label': source['label'],
    };
    return _request(
      'fare-quotes/',
      key: key,
      body: {
        'pickup': point(pickup),
        'destination': point(destination),
        'category_id': category,
      },
    );
  }

  Future<Json> book(String quoteId, String key) =>
      _request('rides/', body: {'quote_id': quoteId}, key: key);

  Future<Json> cancel(String rideId, int version, String key) => _request(
    'rides/$rideId/cancel/',
    body: {'expected_version': version, 'reason': 'changed_plans'},
    key: key,
  );
}

String formatFare(Json fare) {
  final digits = ((fare['amount_minor'] as int) ~/ 100).toString();
  final grouped = digits.replaceAllMapped(
    RegExp(r'(\d)(?=(\d{3})+(?!\d))'),
    (match) => '${match[1]} ',
  );
  return "$grouped so‘m";
}
