export interface TrustedUploaderEntry {
  uid: string;
  name?: string;
  note?: string;
}

export interface KtvOverrides {
  approved_bvids: string[];
  rejected_bvids: string[];
  trusted_uploaders: Array<TrustedUploaderEntry | string>;
  notes: Record<string, string>;
}
