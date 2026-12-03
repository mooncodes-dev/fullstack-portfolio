import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "웹툰 작가 포트폴리오 사이트",
  description: "웹툰 작가의 연재작과 캐릭터 설정을 포트폴리오로 보여주고, 방문자가 작품에 좋아요를 누를 수 있다. 작품 이름으로 프로젝트를 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
