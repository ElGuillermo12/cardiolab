import { createContext, useContext } from "react";

export type SportScope = {
  readOnly: boolean;
  athleteId?: number;
  onDenied?: () => void;
};

export const SportContext = createContext<SportScope>({ readOnly: false });
export const useSport = () => useContext(SportContext);

export function withAthlete(url: string, athleteId?: number) {
  return athleteId === undefined
    ? url
    : `${url}${url.includes("?") ? "&" : "?"}athlete_id=${athleteId}`;
}

export function workoutPath(identifier: string, athleteId?: number) {
  return withAthlete("/workouts/" + encodeURIComponent(identifier), athleteId);
}
