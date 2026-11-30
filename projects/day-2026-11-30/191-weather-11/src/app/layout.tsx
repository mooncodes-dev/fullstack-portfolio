import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "마라톤 대회 날씨 사이트",
  description: "마라톤 대회별 날씨와 기온 정보를 제공하고, 대회 이름으로 날씨 기록을 검색할 수 있다. 방문자가 날씨 기록에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
