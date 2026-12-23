-- 예전 동기화 규칙은 '전남광주통합특별시' 주소를 모두 광주광역시로 저장했다.
-- 전남 시·군의 행만 전라남도로 바로잡는다. 다시 실행해도 안전하다.
update accessibility_places
set sido = '전라남도', updated_at = now()
where address like '전남광주통합특별시%'
  and sido = '광주광역시'
  and split_part(address, ' ', 2) not in ('동구', '서구', '남구', '북구', '광산구', '');
