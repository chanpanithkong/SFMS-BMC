import 'package:http/http.dart' as http;
import 'package:web_socket_channel/web_socket_channel.dart';

http.Client createHttpClient({required bool trustSelfSigned}) => http.Client();

Future<WebSocketChannel> connectWebSocket(
  Uri uri, {
  required String origin,
  required bool trustSelfSigned,
}) async =>
    WebSocketChannel.connect(uri);
