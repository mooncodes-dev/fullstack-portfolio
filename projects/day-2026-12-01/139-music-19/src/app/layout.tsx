import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "합창 음악 추천 사이트",
  description: "합창 명곡과 합창단 공연을 추천하고, 합창단 이름으로 곡을 검색할 수 있다. 방문자가 곡에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
