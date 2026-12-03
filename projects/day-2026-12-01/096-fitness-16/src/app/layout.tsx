import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "플랭크 챌린지 기록 사이트",
  description: "플랭크 챌린지 시간 기록을 공유하고, 날짜별 기록을 추가·수정·삭제할 수 있다. 회원가입과 로그인으로 나만의 플랭크 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
