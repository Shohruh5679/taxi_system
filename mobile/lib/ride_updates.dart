import 'dart:async';
import 'dart:math' as math;

import 'package:web_socket_channel/web_socket_channel.dart';

import 'booking_api.dart';

class RideUpdates {
  RideUpdates(this.api, this.onChange);

  final BookingApi api;
  final void Function() onChange;
  final _random = math.Random();
  String? _rideId;
  WebSocketChannel? _socket;
  StreamSubscription<dynamic>? _subscription;
  Timer? _retry, _heartbeat;
  int _generation = 0;
  int _failures = 0;
  bool _awaitingPong = false;
  bool connected = false;

  void watch(String? rideId) {
    if (_rideId == rideId) return;
    _rideId = rideId;
    _failures = 0;
    _close();
    if (rideId != null) unawaited(_connect(rideId, _generation));
  }

  Future<void> _connect(String id, int generation) async {
    try {
      final uri = await api.rideSocketUri(id);
      if (generation != _generation) return;
      final socket = WebSocketChannel.connect(uri);
      _socket = socket;
      _subscription = socket.stream.listen(
        (event) => _receive(event, generation),
        onDone: () => _reconnect(generation),
        onError: (Object _) => _reconnect(generation),
      );
      await socket.ready.timeout(const Duration(seconds: 6));
      if (generation != _generation) return;
      _heartbeat = Timer.periodic(const Duration(seconds: 12), (_) {
        if (_awaitingPong) {
          _reconnect(generation);
          return;
        }
        _awaitingPong = true;
        socket.sink.add('{"type":"ping"}');
      });
    } on Exception {
      _reconnect(generation);
    }
  }

  void _receive(dynamic event, int generation) {
    if (generation != _generation) return;
    switch (event) {
      case '{"type":"ride.changed"}':
        connected = true;
        _failures = 0;
        onChange();
      case '{"type":"ride.ended"}':
        _close();
        onChange();
      case '{"type":"pong"}':
        _awaitingPong = false;
    }
  }

  void _reconnect(int generation) {
    final id = _rideId;
    if (id == null || generation != _generation) return;
    _close();
    final seconds = math.min(30, 1 << math.min(_failures++, 5));
    final retryGeneration = _generation;
    _retry = Timer(
      Duration(seconds: seconds, milliseconds: _random.nextInt(250)),
      () => unawaited(_connect(id, retryGeneration)),
    );
  }

  void _close() {
    _generation++;
    connected = false;
    _awaitingPong = false;
    _retry?.cancel();
    _heartbeat?.cancel();
    _subscription?.cancel().ignore();
    _subscription = null;
    _socket?.sink.close(1000).ignore();
    _socket = null;
  }
}
