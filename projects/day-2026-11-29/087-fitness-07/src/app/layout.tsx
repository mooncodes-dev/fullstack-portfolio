import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "시니어 걷기 모임 페이지",
  description: "시니어 걷기 모임의 코스와 일정을 기록하고, 코스 이름으로 검색할 수 있다. 관리자가 모임 일정과 참여자를 관리할 수 있다. 회원가입과 로그인으로 모임 회원을 구분한다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
