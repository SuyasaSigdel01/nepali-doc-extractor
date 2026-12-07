import 'package:flutter_test/flutter_test.dart';

import 'package:app/main.dart';

void main() {
  test('toNepaliDigits converts every digit and keeps the rest', () {
    expect(toNepaliDigits('Rs 1,103.20'), 'Rs १,१०३.२०');
  });

  test('formatAmount rounds and groups thousands', () {
    expect(formatAmount(1103.2, 'en'), '1,103');
    expect(formatAmount(1103.2, 'ne'), '१,१०३');
    expect(formatAmount(1234567, 'en'), '1,234,567');
  });

  test('prettyLabel turns snake_case keys into titles', () {
    expect(prettyLabel('payable_amount'), 'Payable Amount');
  });
}
