export const NEEDS_OPTIONS = ['휠체어', '영유아', '임산부', '고령'] as const;
export type Need = (typeof NEEDS_OPTIONS)[number];

export interface TripRequest {
  region: string;
  needs: Need;
  origin?: string;
  date?: string;
}

export interface Place {
  이름: string;
  주소?: string;
  사진?: string;
  전화?: string;
  안심포인트?: string[];
  접근성?: string[];
  검증항목수?: number;
  검증?: string;
  /** 입력한 특정 목적지와 공공 접근성 상세의 일치·검증 상태 */
  목적지상태?: 'verified' | 'needs_check' | 'not_verified';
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
  추천_관광지: Place[];
  추천_음식점?: Place[];
  추천_숙박?: Place[];
  교통거점?: TransportHub[];
  코스_동선?: RouteLeg[];
  장애인콜택시?: Array<{ 센터: string; 예약전화?: string; 휠체어차량?: string }>;
  수유실?: Array<{ 이름: string; 종류?: string; 아빠이용?: string; 전화?: string; 거리_m?: number }>;
  기저귀대_화장실?: Array<{ 이름: string; 기저귀대장소?: string }>;
  여행일_날씨?: { 하늘?: string; 최저기온?: string; 최고기온?: string; 강수확률?: string; 주의?: string; 안내?: string };
}

export type Coverage = 'ok' | 'partial' | 'empty' | 'not_found';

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

export const FACILITY_OPTIONS = [
  '경사로',
  '엘리베이터',
  '장애인 화장실',
  '장애인 주차',
  '수유실',
  '기저귀교환대',
  '점자블록',
  '휠체어 대여',
] as const;
export type Facility = (typeof FACILITY_OPTIONS)[number];

export interface ReportDraft {
  placeName: string;
  address: string;
  needs: Need[];
  facilities: Facility[];
  note: string;
}

export interface ReportReceipt {
  receiptNo: string;
  status: 'pending' | 'approved' | 'rejected';
  photosSubmitted: number;
  photosStored: number;
}

export interface SavedRoute {
  id: string;
  createdAt: string;
  request: TripRequest;
  result: TripResult;
}