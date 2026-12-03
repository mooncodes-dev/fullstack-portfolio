import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "아트 디렉터 포트폴리오 사이트",
  description: "아트 디렉터의 캠페인 작업과 비주얼을 포트폴리오로 보여주고, 방문자가 캠페인에 좋아요를 누를 수 있다. 브랜드 이름으로 프로젝트를 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
