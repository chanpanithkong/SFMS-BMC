import 'dart:io';

import 'package:http/http.dart' as http;
import 'package:http/io_client.dart';
import 'package:web_socket_channel/io.dart';
import 'package:web_socket_channel/web_socket_channel.dart';

http.Client createHttpClient({required bool trustSelfSigned}) {
  final io = HttpClient()..connectionTimeout = const Duration(seconds: 10);
  if (trustSelfSigned) {
    io.badCertificateCallback = (_, _, _) => true;
  }
  return IOClient(io);
}

Future<WebSocketChannel> connectWebSocket(
  Uri uri, {
  required String origin,
  required bool trustSelfSigned,
}) async {
  final io = HttpClient();
  if (trustSelfSigned) {
    io.badCertificateCallback = (_, _, _) => true;
  }
  final socket = await WebSocket.connect(
    uri.toString(),
    headers: {'Origin': origin},
    customClient: io,
  );
  return IOWebSocketChannel(socket);
}
