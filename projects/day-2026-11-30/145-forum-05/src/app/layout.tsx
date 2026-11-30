import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "드론 입문 포럼",
  description: "드론 입문 질문과 비행 팁을 나누고, 드론 모델 이름으로 게시글을 검색할 수 있다. 회원가입과 로그인으로 나만의 질문을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
