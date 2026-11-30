import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "청소년 체력 관리 페이지",
  description: "청소년의 체력 훈련과 성장 기록을 정리하고, 회원가입과 로그인으로 나만의 체력 기록을 관리할 수 있다. 방문자가 기록에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
