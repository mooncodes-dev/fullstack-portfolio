import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "마라톤 훈련 포럼",
  description: "마라톤 훈련 질문과 대회 정보를 나누고, 대회 이름으로 게시글을 검색할 수 있다. 회원가입과 로그인으로 나만의 질문을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
