import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "전자 음악 추천 사이트",
  description: "전자 음악과 DJ 믹스를 추천하고, DJ 이름으로 음악을 검색할 수 있다. 방문자가 음악에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
