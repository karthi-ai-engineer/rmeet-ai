// Vite: "?url&no-inline" gives the URL of the file as its own asset (the call page's AudioWorklets).
declare module "*?url&no-inline" {
  const url: string;
  export default url;
}
