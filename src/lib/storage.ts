import type { Need, SavedRoute } from '../types';

const PROFILE_KEY = 'clearroute.profile.v1';
const SAVED_KEY = 'clearroute.saved-routes.v1';

export interface LocalProfile {
  need: Need;
  region: string;
}

export function loadProfile(): LocalProfile {
  try {
    const value = window.localStorage.getItem(PROFILE_KEY);
    if (!value) return { need: '휠체어', region: '서울' };
    return JSON.parse(value) as LocalProfile;
  } catch {
    return { need: '휠체어', region: '서울' };
  }
}

export function saveProfile(profile: LocalProfile) {
  try {
    window.localStorage.setItem(PROFILE_KEY, JSON.stringify(profile));
  } catch {
    // 저장 공간을 사용할 수 없더라도 검색 기능은 계속 제공한다.
  }
}

export function loadSavedRoutes(): SavedRoute[] {
  try {
    const value = window.localStorage.getItem(SAVED_KEY);
    return value ? (JSON.parse(value) as SavedRoute[]) : [];
  } catch {
    return [];
  }
}

export function saveSavedRoutes(routes: SavedRoute[]) {
  try {
    window.localStorage.setItem(SAVED_KEY, JSON.stringify(routes));
  } catch {
    // 저장 실패는 화면의 검색 결과를 막지 않는다.
  }
}