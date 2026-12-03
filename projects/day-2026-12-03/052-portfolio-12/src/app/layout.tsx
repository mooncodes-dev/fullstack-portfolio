import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "무대 디자이너 포트폴리오 사이트",
  description: "무대 디자이너의 무대 모형과 공연 사진을 포트폴리오로 보여주고, 공연 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 무대 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
