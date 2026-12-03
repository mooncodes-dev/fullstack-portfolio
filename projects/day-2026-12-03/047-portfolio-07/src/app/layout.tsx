import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "모션 그래픽 디자이너 포트폴리오 사이트",
  description: "모션 그래픽 디자이너의 애니메이션 작업과 스토리보드를 포트폴리오로 보여주고, 방문자가 작업에 좋아요를 누를 수 있다. 작업 이름으로 프로젝트를 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
