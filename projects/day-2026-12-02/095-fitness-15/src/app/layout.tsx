import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 배드민턴 동호회 기록 페이지",
  description: "배드민턴 경기와 연습 기록을 공유하고, 대회 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 경기 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
