import 'dart:convert';
import 'dart:math' as math;

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import 'booking_api.dart';

class RideMap extends StatelessWidget {
  const RideMap({super.key, required this.ride});
  final Json ride;

  static final _roads = rootBundle
      .loadString('assets/khiva_roads.json')
      .then(
        (source) =>
            ((jsonDecode(source) as Json)['roads'] as List).cast<Json>(),
      );

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final tracking = ride['tracking'] as Json;
    final position = tracking['point'] as Json?;
    final stale = tracking['stale'] == true;
    final message = switch (tracking['source']) {
      'demo' => 'Sinov haydovchisi GPS yubormayapti.',
      _ when position == null => 'GPS joylashuvi mavjud emas.',
      _ when stale => 'GPS signali eskirgan. Oxirgi joylashuv ko‘rsatilgan.',
      _ => 'Haydovchi joylashuvi yangilanmoqda.',
    };
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text('Haydovchi joylashuvi', style: theme.textTheme.titleMedium),
        const SizedBox(height: 4),
        Text(message),
        const SizedBox(height: 8),
        FutureBuilder<List<Json>>(
          future: _roads,
          builder: (context, snapshot) {
            if (snapshot.connectionState != ConnectionState.done) {
              return const LinearProgressIndicator();
            }
            return Semantics(
              label: 'Safar xaritasi',
              image: true,
              child: ClipRRect(
                borderRadius: BorderRadius.circular(16),
                child: SizedBox(
                  width: double.infinity,
                  height: 248,
                  child: CustomPaint(
                    painter: _RoadMap(
                      roads: snapshot.data ?? const [],
                      pickup: _coordinates(ride['pickup'] as Json),
                      destination: _coordinates(ride['destination'] as Json),
                      driver: position == null ? null : _coordinates(position),
                      stale: stale,
                    ),
                  ),
                ),
              ),
            );
          },
        ),
        Wrap(
          spacing: 12,
          runSpacing: 4,
          children: [
            const _KeyItem(color: Color(0xFF12675C), label: 'Jo‘nash'),
            const _KeyItem(color: Color(0xFFB4560A), label: 'Manzil'),
            if (position != null)
              _KeyItem(
                color: stale
                    ? const Color(0xFF637171)
                    : const Color(0xFF215CB5),
                label: 'Mashina',
              ),
          ],
        ),
        TextButton(
          onPressed: () =>
              launchUrl(Uri.parse('https://www.openstreetmap.org/copyright')),
          child: const Text('© OpenStreetMap contributors · ODbL'),
        ),
      ],
    );
  }
}

class _KeyItem extends StatelessWidget {
  const _KeyItem({required this.color, required this.label});
  final Color color;
  final String label;

  @override
  Widget build(BuildContext context) => Row(
    mainAxisSize: MainAxisSize.min,
    children: [
      Icon(Icons.circle, size: 9, color: color),
      const SizedBox(width: 5),
      Text(label, style: Theme.of(context).textTheme.bodySmall),
    ],
  );
}

// A small-area projection with longitude scaled at Khiva's latitude.
Offset _project(num lng, num lat) =>
    Offset((lng.toDouble() - 60.36) * .75, 41.38 - lat.toDouble());

Offset _coordinates(Json point) =>
    _project(point['lng'] as num, point['lat'] as num);

class _RoadMap extends CustomPainter {
  const _RoadMap({
    required this.roads,
    required this.pickup,
    required this.destination,
    required this.driver,
    required this.stale,
  });

  final List<Json> roads;
  final Offset pickup, destination;
  final Offset? driver;
  final bool stale;

  @override
  void paint(Canvas canvas, Size size) {
    final markers = [pickup, destination, ?driver];
    var low = markers.first;
    var high = low;
    for (final marker in markers.skip(1)) {
      low = Offset(math.min(low.dx, marker.dx), math.min(low.dy, marker.dy));
      high = Offset(math.max(high.dx, marker.dx), math.max(high.dy, marker.dy));
    }
    final span = high - low;
    final scale = math.min(
      size.width / (span.dx + .005),
      size.height / (span.dy + .005),
    );
    final center = (high + low) / 2;
    final origin = size.center(Offset.zero);
    Offset screen(Offset point) => (point - center) * scale + origin;

    canvas.clipRect(Offset.zero & size);
    canvas.drawColor(const Color(0xFFE9EFE4), BlendMode.src);
    final stroke = Paint()
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;
    for (final road in roads) {
      final path = Path();
      final points = road['points'] as List;
      for (var index = 0; index < points.length; index++) {
        final pair = points[index] as List;
        final point = screen(_project(pair[0] as num, pair[1] as num));
        if (index == 0) {
          path.moveTo(point.dx, point.dy);
        } else {
          path.lineTo(point.dx, point.dy);
        }
      }
      final major = road['major'] == true;
      stroke
        ..color = major ? const Color(0xFFF7E2AD) : const Color(0xFFFCFBF8)
        ..strokeWidth = major ? 3.5 : 1.4;
      canvas.drawPath(path, stroke);
    }

    void mark(Offset point, Color color, double radius) {
      final at = screen(point);
      canvas.drawCircle(at, radius + 2, Paint()..color = Colors.white);
      canvas.drawCircle(at, radius, Paint()..color = color);
    }

    mark(pickup, const Color(0xFF12675C), 6);
    mark(destination, const Color(0xFFB4560A), 6);
    if (driver case final position?) {
      mark(
        position,
        stale ? const Color(0xFF637171) : const Color(0xFF215CB5),
        8,
      );
    }
  }

  @override
  bool shouldRepaint(_RoadMap oldDelegate) =>
      oldDelegate.driver != driver ||
      oldDelegate.stale != stale ||
      oldDelegate.pickup != pickup ||
      oldDelegate.destination != destination ||
      oldDelegate.roads != roads;
}
