export const NEEDS_OPTIONS = ['영유아', '임산부', '휠체어', '고령'] as const;
export type Need = (typeof NEEDS_OPTIONS)[number];

/** 화면에 보여줄 조건 이름. 서버로 보내는 값은 NEEDS_OPTIONS를 그대로 쓴다. */
export const NEED_LABEL: Record<Need, string> = {
  영유아: '영유아',
  임산부: '임산부',
  휠체어: '휠체어',
  고령: '고령자',
};

/** 세부 조건. 결과를 지우지 않고 우선순위를 올리는 정렬 기준으로 쓴다. */
export const DETAIL_OPTIONS = [
  '경사로',
  '엘리베이터',
  '장애인 화장실',
  '장애인 주차',
  '수유실',
  '기저귀교환대',
  '점자블록',
  '휠체어 대여',
] as const;
export type DetailOption = (typeof DETAIL_OPTIONS)[number];

/** 조건별로 기본 제안하는 세부 항목. */
export const DETAIL_SUGGESTION: Record<Need, DetailOption[]> = {
  영유아: ['경사로', '수유실', '기저귀교환대', '엘리베이터'],
  임산부: ['엘리베이터', '장애인 화장실', '경사로'],
  휠체어: ['경사로', '엘리베이터', '장애인 화장실', '장애인 주차', '휠체어 대여'],
  고령: ['엘리베이터', '경사로', '장애인 화장실'],
};

/** 세부 항목이 실제 접근성 배지에 나타나는 표현. */
export const DETAIL_KEYWORDS: Record<DetailOption, string[]> = {
  경사로: ['경사로', '턱이 없', '무장애', '주출입구'],
  엘리베이터: ['엘리베이터', '승강기'],
  '장애인 화장실': ['장애인 화장실', '화장실'],
  '장애인 주차': ['장애인 주차', '주차'],
  수유실: ['수유실', '수유'],
  기저귀교환대: ['기저귀', '영유아 편의', '유아용 의자'],
  점자블록: ['점자블록', '점자'],
  '휠체어 대여': ['휠체어: 대여', '휠체어 대여'],
};

export interface TripRequest {
  region: string;
  needs: Need;
  details?: DetailOption[];
  origin?: string;
  date?: string;
}

/** 공공데이터 문장을 서버가 읽은 결과. unknown은 적혀 있지 않거나 뜻이 분명하지 않은 경우다. */
export type FacilityStatus = 'available' | 'limited' | 'unavailable' | 'unknown';

export interface FacilityFact {
  항목: string;
  이름: string;
  내용: string;
  상태: FacilityStatus;
}

export type Contributor = 'visitor' | 'surveyor' | 'facility';

/** 현장에서 직접 잰 값. 검수를 통과한 것만 내려온다. */
export interface MeasuredValue {
  값: number | boolean;
  확인일: string;
  확인자: Contributor;
  오래됨?: boolean;
  /** 서로 다른 두 사람의 값이 맞는지. 어긋나면 비교에 쓰지 않는다. */
  확인정도?: 'confirmed' | 'single' | 'conflict';
}

export interface Place {
  콘텐츠ID?: string;
  이름: string;
  주소?: string;
  사진?: string;
  전화?: string;
  안심포인트?: string[];
  접근성?: string[];
  /** 없거나 이용하기 어렵다고 적힌 항목. 좋은 정보와 섞지 않는다. */
  주의사항?: string[];
  시설상태?: FacilityFact[];
  실측?: Record<string, MeasuredValue>;
  실측_확인일?: string;
  정보수집일?: string | null;
  검증항목수?: number;
  검증?: string;
  /** 입력한 특정 목적지와 공공 접근성 상세의 일치·검증 상태 */
  목적지상태?: 'verified' | 'needs_check' | 'not_verified' | 'difficult';
  거리_m?: number;
  허브_km?: number;
  허브_분?: number;
  좌표?: { x?: string; y?: string };
}

export interface RouteLeg {
  from: string;
  to: string;
  거리_m?: number;
  소요_분?: number;
  지도?: string;
}

export interface TransportHub {
  종류: string;
  이름: string;
  거리_m?: number;
  전화?: string;
}

export interface TripResult {
  지역: string;
  요청_니즈?: string;
  안내?: string;
  /** 같은 이름의 시군구가 여러 곳일 때 고를 후보 */
  지역_후보?: string[];
  추천_관광지: Place[];
  추천_음식점?: Place[];
  추천_숙박?: Place[];
  교통거점?: TransportHub[];
  코스_동선?: RouteLeg[];
  장애인콜택시?: Array<{ 센터: string; 예약전화?: string; 휠체어차량?: string }>;
  수유실?: Array<{ 이름: string; 종류?: string; 아빠이용?: string; 전화?: string; 거리_m?: number }>;
  기저귀대_화장실?: Array<{ 이름: string; 기저귀대장소?: string }>;
  /** 적은 시군구에 맞는 곳이 없어 가까운 다른 시군구를 대신 찾았다 */
  다른_지역?: boolean;
  여행일_날씨?: { 하늘?: string; 최저기온?: string; 최고기온?: string; 강수확률?: string; 주의?: string; 안내?: string };
}

export type Coverage = 'ambiguous' | 'ok' | 'partial' | 'empty' | 'not_found';

export interface RecommendationResponse {
  data: TripResult;
  meta: {
    mode: 'live' | 'demo';
    updatedAt: string;
    source: string;
    coverage?: Coverage;
    placeCount?: number;
  };
}

export const FACILITY_OPTIONS = DETAIL_OPTIONS;
export type Facility = DetailOption;

export interface ReportDraft {
  placeName: string;
  address: string;
  needs: Need[];
  facilities: Facility[];
  note: string;
}

export interface FieldCheckDraft {
  placeName: string;
  address: string;
  contentId: string;
  contributor: 'visitor' | 'facility';
  checkedOn: string;
  measurements: Record<string, number | boolean>;
  note: string;
}

export interface FieldCheckReceipt {
  receiptNo: string;
  itemCount: number;
  photosStored: number;
}

/** 제보 리워드 조건. 0원이면 운영하지 않는다. */
export interface ReportProgram {
  rewardWon: number;
  perPlace: number;
  perMonth: number;
  minPhotos: number;
}

export interface FieldCheckStatus {
  receiptNo: string;
  status: 'pending' | 'approved' | 'rejected';
  placeName: string;
  reviewerNote: string | null;
  rewardWon: number;
  rewardPaid: boolean;
}

export interface ReportReceipt {
  receiptNo: string;
  status: 'pending' | 'approved' | 'rejected';
  photosSubmitted: number;
  photosStored: number;
}

export interface SavedAlerts {
  weather: boolean;
  place: boolean;
  agreed: boolean;
}

export interface SavedRoute {
  id: string;
  createdAt: string;
  updatedAt?: string;
  request: TripRequest;
  result: TripResult;
  alerts?: SavedAlerts;
}
