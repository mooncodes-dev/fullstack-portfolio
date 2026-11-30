import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "출근길 계단 운동 페이지",
  description: "출근길 계단 오르기 기록과 칼로리를 정리하고, 회원가입과 로그인으로 나만의 계단 기록을 관리할 수 있다. 건물 이름으로 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
