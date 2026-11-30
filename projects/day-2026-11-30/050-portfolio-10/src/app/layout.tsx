import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "광고 카피 포트폴리오",
  description: "쓴 광고 문구와 캠페인 사례를 올리고, 캠페인 이름으로 검색할 수 있다. 방문자가 문구에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
