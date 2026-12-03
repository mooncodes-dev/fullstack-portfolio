import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "햄스터 키우기 포럼",
  description: "햄스터 키우기 질문과 답변을 나누고, 햄스터 사진을 파일로 업로드할 수 있다. 회원가입과 로그인으로 나만의 질문을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
