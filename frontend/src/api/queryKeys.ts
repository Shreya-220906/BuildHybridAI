export const qk = {
  me: ['me'], programs: ['programs'], program: (c: string) => ['program', c], orgs: (p?: any) => ['orgs', p], users: (p?: any) => ['users', p], enums: ['enums'],
  patients: (q?: string, page?: number) => ['patients', q, page], patient: (id: string) => ['patient', id], journey: (id: string) => ['patientJourney', id],
  preview: (c?: string, v?: any) => ['preview', c, v],
  cases: (f?: any) => ['cases', f], myCases: (f?: any) => ['myCases', f], myPatientCases: ['myPatientCases'], case: (id: string) => ['case', id], closure: (id: string) => ['closure', id],
  explain: (id: string, l: string) => ['explain', id, l], outbox: (id?: string) => ['outbox', id],
  consult: (id: string) => ['consult', id], consultInbox: (s?: string) => ['consultInbox', s], referralInbox: (s?: string) => ['referralInbox', s],
  providers: (id: string, p?: any) => ['providers', id, p], slots: (id: string, p?: any) => ['slots', id, p],
  alerts: (f?: any) => ['alerts', f], analytics: (n: string, p?: any) => ['analytics', n, p], sim: ['sim'], health: ['health'],
};
// Prefixes invalidated after any mutation (spec §10: case(id), cases, alerts + dependants)
export const INVALIDATE = ['case', 'cases', 'myCases', 'myPatientCases', 'alerts', 'consult', 'consultInbox', 'referralInbox', 'slots', 'closure', 'analytics', 'patientJourney', 'outbox', 'providers', 'explain', 'sim', 'patient'];
