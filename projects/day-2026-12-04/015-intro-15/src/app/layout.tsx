import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "마라톤 완주자의 자기소개 페이지",
  description: "마라톤 완주자의 훈련 과정과 대회 기록을 소개하고, 대회 이름으로 소개글을 검색할 수 있다. 회원가입과 로그인으로 나만의 훈련 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
