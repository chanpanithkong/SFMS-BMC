import 'package:http/http.dart' as http;
import 'package:web_socket_channel/web_socket_channel.dart';

import 'http_transport_web.dart' if (dart.library.io) 'http_transport_io.dart' as impl;

http.Client createHttpClient({required bool trustSelfSigned}) =>
    impl.createHttpClient(trustSelfSigned: trustSelfSigned);

Future<WebSocketChannel> connectWebSocket(
  Uri uri, {
  required String origin,
  required bool trustSelfSigned,
}) =>
    impl.connectWebSocket(uri, origin: origin, trustSelfSigned: trustSelfSigned);
