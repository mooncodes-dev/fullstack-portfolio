import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "북 디자이너 포트폴리오 사이트",
  description: "북 디자이너의 표지 작업과 판형 실험을 포트폴리오로 보여주고, 방문자가 표지에 좋아요를 누를 수 있다. 책 제목으로 프로젝트를 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
